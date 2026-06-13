"""Trade Monitor: polls tracked wallets for new trades and triggers copy execution.

Main entry point for the Copy Trading Bot.

Usage:
    python src/trade_monitor.py              # Start monitoring
    python src/trade_monitor.py --scan-once  # Run one scan cycle then exit
"""

import argparse
import json
import logging
import logging.handlers
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    DB_PATH, DRY_RUN, DISCORD_WEBHOOK_URL, INITIAL_BALANCE,
    LOG_DIR, POLYGON_PRIVATE_KEY, POLYMARKET_WALLET_ADDRESS,
    DATA_API_URL, MONITOR_POLL_INTERVAL, WALLETS_JSON,
    FILL_PREMIUM, AUTO_EXIT_PRICE, COPY_MAX_SINGLE_TRADE_PCT,
    TAKE_PROFIT_PCT, STOP_LOSS_PCT,
)
from src.position_store import PositionStore
from src.risk_manager import RiskManager
from src.copy_executor import CopyExecutor
from src.discord_reporter import DiscordReporter

import requests

logger = logging.getLogger("copy_bot")


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / "copy_bot.log", maxBytes=5_000_000, backupCount=3,
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.addHandler(logging.StreamHandler())
    logger.setLevel(logging.INFO)


def load_tracked_wallets() -> list[dict]:
    """Load wallet list from wallets.json or DB."""
    if WALLETS_JSON.exists():
        with open(WALLETS_JSON) as f:
            data = json.load(f)
            return data.get("wallets", [])
    return []


def fetch_recent_trades(wallet_address: str, limit: int = 5) -> list[dict]:
    """Fetch most recent trades for a wallet from Data API."""
    try:
        resp = requests.get(
            f"{DATA_API_URL}/trades",
            params={"user": wallet_address, "limit": limit, "side": "BUY"},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error(f"Fetch trades failed for {wallet_address[:10]}: {e}")
        return []


class TradeMonitor:
    def __init__(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.store = PositionStore(db_path=str(DB_PATH))
        self.risk = RiskManager(balance=INITIAL_BALANCE)
        self.discord = DiscordReporter(webhook_url=DISCORD_WEBHOOK_URL)
        self.executor = CopyExecutor(
            store=self.store,
            risk_manager=self.risk,
            discord=self.discord,
            dry_run=DRY_RUN,
            private_key=POLYGON_PRIVATE_KEY,
            wallet_address=POLYMARKET_WALLET_ADDRESS,
            fill_premium=FILL_PREMIUM,
            auto_exit_price=AUTO_EXIT_PRICE,
            max_single_pct=COPY_MAX_SINGLE_TRADE_PCT,
            balance=INITIAL_BALANCE,
            take_profit_pct=TAKE_PROFIT_PCT,
            stop_loss_pct=STOP_LOSS_PCT,
        )
        # Track ALL seen tx hashes (persisted to DB) to avoid duplicates across restarts
        self.seen_hashes: set[str] = self.store.get_all_seen_hashes()
        logger.info(f"Loaded {len(self.seen_hashes)} seen tx hashes from DB")
        # Startup time — ignore trades older than this (unix timestamp)
        self.started_at = int(datetime.now(timezone.utc).timestamp())

    def check_wallet(self, wallet_config: dict):
        """Check one tracked wallet for new trades."""
        address = wallet_config["address"]
        trades = fetch_recent_trades(address, limit=3)

        for trade in trades:
            tx_hash = trade.get("transactionHash", "")
            if not tx_hash:
                continue

            # Skip already seen trades
            if tx_hash in self.seen_hashes:
                continue

            # Mark as seen immediately (in memory + DB)
            self.seen_hashes.add(tx_hash)
            self.store.add_seen_hash(tx_hash, address)

            # Skip old trades (before bot started) — only copy NEW trades
            trade_timestamp = trade.get("timestamp", 0)
            try:
                ts = int(trade_timestamp) if trade_timestamp else 0
            except (ValueError, TypeError):
                ts = 0
            if ts > 0 and ts < self.started_at:
                logger.info(f"SKIP OLD: {address[:10]}... {trade.get('title','')} (before bot start)")
                continue

            side = trade.get("side", "")
            if side != "BUY":
                continue  # Only copy BUY trades (MVP)

            # Apply wallet-specific filters
            filters = wallet_config.get("filters", {})
            if not filters.get("copy_buy", True):
                continue

            min_size = filters.get("min_trade_size", 0)
            trade_size = float(trade.get("size", 0)) * float(trade.get("price", 0))
            if trade_size < min_size:
                continue

            price = float(trade.get("price", 0))
            price_range = filters.get("price_range", [0.05, 0.90])
            if price < price_range[0] or price > price_range[1]:
                continue

            signal = {
                "wallet": address,
                "tx_hash": tx_hash,
                "market_id": trade.get("conditionId", ""),
                "token_id": trade.get("asset", ""),
                "market_title": trade.get("title", ""),
                "side": side,
                "price": price,
                "size": float(trade.get("size", 0)),
            }

            logger.info(f"SIGNAL: {address[:10]}... {side} {signal['market_title']} @ {price:.4f}")
            result = self.executor.execute_copy(signal)
            logger.info(f"RESULT: executed={result['executed']} {'[DRY RUN]' if result.get('dry_run') else ''}")

    def run(self, poll_interval: int = MONITOR_POLL_INTERVAL):
        """Main monitoring loop."""
        logger.info(f"Copy Trading Bot started | DRY_RUN={DRY_RUN} | Balance=${INITIAL_BALANCE}")
        self.discord.send(f"\U0001f680 **Copy Bot Started** | DRY_RUN={DRY_RUN} | Balance=${INITIAL_BALANCE}")

        while True:
            try:
                wallets = load_tracked_wallets()
                if not wallets:
                    logger.warning("No tracked wallets in wallets.json")
                    time.sleep(poll_interval)
                    continue

                for w in wallets:
                    self.check_wallet(w)
                    time.sleep(1)  # Rate limit between wallets

                # Check exit conditions on open positions
                exit_results = self.executor.check_exits()
                for er in exit_results:
                    if er.get("closed"):
                        logger.info(f"CLOSED trade#{er['trade_id']}: {er['reason']} | P&L: ${er['pnl']:+.2f}")

            except KeyboardInterrupt:
                logger.info("Shutting down...")
                self.discord.send("\U0001f6d1 **Copy Bot Stopped**")
                break
            except Exception as e:
                logger.error(f"Monitor loop error: {e}\n{traceback.format_exc()}")

            time.sleep(poll_interval)


def main():
    parser = argparse.ArgumentParser(description="Polymarket Copy Trading Bot")
    parser.add_argument("--scan-once", action="store_true", help="Run one check cycle then exit")
    args = parser.parse_args()

    setup_logging()
    monitor = TradeMonitor()

    if args.scan_once:
        wallets = load_tracked_wallets()
        for w in wallets:
            monitor.check_wallet(w)
        logger.info("Single scan complete.")
    else:
        monitor.run()


if __name__ == "__main__":
    main()
