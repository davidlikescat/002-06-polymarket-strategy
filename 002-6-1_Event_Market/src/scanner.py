#!/usr/bin/env python3
"""Polymarket Arbitrage Bot - Main Scanner.

Two independent entry points:

  run_scan() — AI opportunity scanning + trade execution (30-min cycle):
    1. Check halt status & loss limits
    2. Fetch market snapshot
    3. Detect Type C mispricing (Claude CLI)
    4. Execute approved trades through risk gates
    5. Report events to Discord

  run_monitor() — Position price monitoring + exit execution (1-min cycle):
    1. Fetch current price per open position (lightweight)
    2. Check stop-loss, confidence exit, hold-to-settlement
    3. Execute sell orders when exit conditions are met
    4. Send Discord alerts on sell events and hourly summaries

Usage:
    python src/scanner.py             # Normal AI scan cycle
    python src/scanner.py --monitor   # Position monitor cycle
    python src/scanner.py --init      # Initialize DB + test API
    python src/scanner.py --dry-run   # Same as normal (DRY_RUN in .env controls trades)
"""

import argparse
import fcntl
import logging
import logging.handlers
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Ensure project root is on sys.path so imports work when run as a script
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    DB_PATH,
    DRY_RUN,
    DISCORD_WEBHOOK_URL,
    INITIAL_BALANCE,
    LOG_DIR,
    POLYGON_PRIVATE_KEY,
    POLYMARKET_WALLET_ADDRESS,
    CHAIN_ID,
    STOP_LOSS_CAPITAL_PCT,
    HOLD_TO_SETTLEMENT_DAYS,
    FILL_PREMIUM,
    CONFIDENCE_EXIT_BUFFER,
    CONFIDENCE_EXIT_CAP,
    TYPE_C_MIN_CONFIDENCE,
    TYPE_C_MIN_EDGE_PCT,
    TYPE_C_MIN_VOLUME_24H,
    TYPE_C_MAX_HOURS_TO_RESOLUTION,
    CLAUDE_CLI_TIMEOUT,
    MAX_SINGLE_TRADE_PCT,
    MAX_SINGLE_TRADE_TYPE_C_PCT,
    MAX_OPEN_POSITIONS_PCT,
    MAX_POSITIONS_COUNT,
    DAILY_LOSS_LIMIT_PCT,
    WEEKLY_LOSS_LIMIT_PCT,
    MARKET_SCAN_LIMIT,
    CLAUDE_MODEL,
    TYPE_C_MAX_ANALYZE,
)
from src.market_data import MarketDataCollector
from src.type_c_analyzer import TypeCAnalyzer
from src.risk_manager import RiskManager
from src.trader import Trader
from src.position_store import PositionStore
from src.discord_reporter import DiscordReporter

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("scanner")
logger.setLevel(logging.DEBUG)

# M5: Rotating file handler — 10MB per file, keep 5 backups
_fh = logging.handlers.RotatingFileHandler(
    LOG_DIR / "scanner.log", maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
)
_fh.setLevel(logging.DEBUG)
_fh.setFormatter(
    logging.Formatter("%(asctime)s [%(levelname)s] %(name)s - %(message)s")
)
logger.addHandler(_fh)

# Ensure submodule loggers (type_c_analyzer, etc.) also write to scanner.log
for _mod in ("src.type_c_analyzer", "src.market_data", "src.risk_manager", "src.trader"):
    _ml = logging.getLogger(_mod)
    _ml.setLevel(logging.DEBUG)
    _ml.addHandler(_fh)

# Console handler - info+
_ch = logging.StreamHandler()
_ch.setLevel(logging.INFO)
_ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_ch)


# =========================================================================
# init_db  --  called with --init
# =========================================================================
def init_db() -> None:
    """Initialize SQLite database, set initial balance, and test the API."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    logger.info("Initializing database at %s ...", DB_PATH)
    store = PositionStore(str(DB_PATH))

    # Set initial balance if it's currently 0 (first run)
    state = store.get_bot_state()
    if state["balance"] == 0.0:
        store.update_bot_state(balance=INITIAL_BALANCE)
        logger.info("Initial balance set to $%.2f", INITIAL_BALANCE)
    else:
        logger.info("Existing balance: $%.2f (not overwriting)", state["balance"])

    logger.info("Database tables ready.")

    # Test Polymarket API connection
    logger.info("Testing Polymarket Gamma API connection ...")
    collector = MarketDataCollector()
    markets = collector.get_market_snapshot(limit=20)

    if markets:
        logger.info("API OK - fetched %d markets:", len(markets))
        for m in markets:
            yes_p = m["yes_price"] or 0
            no_p = m["no_price"] or 0
            logger.info(
                "  [%s] YES=%.4f  NO=%.4f  vol=$%.0f  %s",
                m["market_id"][:8],
                yes_p,
                no_p,
                float(m.get("volume_24h", 0) or 0),
                m["title"][:60],
            )
            # Persist to DB
            store.upsert_market(
                market_id=m["market_id"],
                title=m["title"],
                yes_token_id=m["yes_token_id"],
                no_token_id=m["no_token_id"],
                yes_price=yes_p,
                no_price=no_p,
                volume_24h=float(m.get("volume_24h", 0) or 0),
                end_date=m.get("end_date"),
            )
    else:
        logger.warning("API returned 0 markets - check network or API status.")

    store.close()
    logger.info("init_db complete.")


# =========================================================================
# Helper: compute hours until market resolution
# =========================================================================
def _market_analyzability_score(m: dict) -> float:
    """Score a market for Type C analysis priority (higher = better candidate).

    Factors:
    - Price range: 0.15-0.85 has more room for edge (vs near 0 or 1)
    - Time urgency: closer resolution = more actionable
    - Volume: lower volume = less efficient = more opportunity (niche bonus)
    """
    yes_price = float(m.get("yes_price", 0) or 0)
    volume = float(m.get("volume_24h", 0) or 0)
    hours = _hours_to_resolution(m.get("end_date"))

    # Price score: peak at 0.30-0.70 (most room for edge), zero near 0 or 1
    if 0.15 <= yes_price <= 0.85:
        price_score = 1.0 - abs(yes_price - 0.50) * 1.5  # 0.25-1.0 range
    else:
        price_score = 0.1  # near-certain markets rarely have edge

    # Time score: shorter = more actionable, but not expired
    if hours <= 0:
        time_score = 0.0
    elif hours <= 24:
        time_score = 1.0
    elif hours <= 72:
        time_score = 0.8
    elif hours <= 168:
        time_score = 0.6
    else:
        time_score = 0.4

    # Niche bonus: lower volume markets tend to be less efficiently priced
    if volume < 50000:
        niche_score = 1.0
    elif volume < 200000:
        niche_score = 0.8
    elif volume < 500000:
        niche_score = 0.6
    else:
        niche_score = 0.4

    return price_score * 0.5 + time_score * 0.3 + niche_score * 0.2


def _hours_to_resolution(end_date_str: Optional[str]) -> float:
    """Return hours from now until end_date. Returns 9999 if unknown."""
    if not end_date_str:
        return 9999.0
    try:
        end_dt = datetime.fromisoformat(end_date_str.replace("Z", "+00:00"))
        delta = end_dt - datetime.now(timezone.utc)
        return max(delta.total_seconds() / 3600.0, 0.0)
    except (ValueError, TypeError):
        return 9999.0


# =========================================================================
# run_scan  --  one 30-second cycle
# =========================================================================
def run_scan() -> None:
    """Execute one full scan cycle."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    # M1: Prevent concurrent execution via lock file
    lock_path = DB_PATH.parent / "scanner.lock"
    lock_file = open(lock_path, "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        logger.warning("Another scanner instance is running. Skipping.")
        lock_file.close()
        return

    # -- Instantiate components ------------------------------------------
    store = PositionStore(str(DB_PATH))
    collector = MarketDataCollector()
    type_c = TypeCAnalyzer(
        min_confidence=TYPE_C_MIN_CONFIDENCE,
        min_edge_pct=TYPE_C_MIN_EDGE_PCT,
        timeout=CLAUDE_CLI_TIMEOUT,
        model=CLAUDE_MODEL,
    )
    risk = RiskManager(
        balance=INITIAL_BALANCE,
        max_single_pct=MAX_SINGLE_TRADE_PCT,
        max_single_type_c_pct=MAX_SINGLE_TRADE_TYPE_C_PCT,
        max_open_pct=MAX_OPEN_POSITIONS_PCT,
        daily_limit=DAILY_LOSS_LIMIT_PCT,
        weekly_limit=WEEKLY_LOSS_LIMIT_PCT,
    )
    trader = Trader(
        private_key=POLYGON_PRIVATE_KEY,
        wallet_address=POLYMARKET_WALLET_ADDRESS,
        dry_run=DRY_RUN,
        chain_id=CHAIN_ID,
    )
    discord = DiscordReporter(webhook_url=DISCORD_WEBHOOK_URL)

    try:
        # ==============================================================
        # Step 1: Load bot state, check halt status, reset PnL counters
        # ==============================================================
        state = store.get_bot_state()
        balance = state["balance"]
        daily_pnl = state["daily_pnl"]
        weekly_pnl = state["weekly_pnl"]
        is_halted = bool(state["is_halted"])

        # C4: Reset daily PnL at midnight UTC, weekly PnL on Monday UTC
        now_utc = datetime.now(timezone.utc)
        last_scan = state.get("last_scan_at")
        if last_scan:
            try:
                last_dt = datetime.fromisoformat(last_scan)
                # Daily reset: different date
                if last_dt.date() < now_utc.date():
                    # Record yesterday's PnL before resetting
                    yesterday = last_dt.date().isoformat()
                    store.record_daily_pnl(
                        date=yesterday,
                        total_pnl=daily_pnl,
                        total_trades=0,
                        wins=0,
                        losses=0,
                        balance=balance,
                    )
                    daily_pnl = 0.0
                    store.update_bot_state(daily_pnl=0.0)
                    logger.info("Daily PnL reset (new day: %s)", now_utc.date().isoformat())

                # Weekly reset: crossed Monday boundary
                if last_dt.isocalendar()[1] < now_utc.isocalendar()[1] or last_dt.year < now_utc.year:
                    weekly_pnl = 0.0
                    store.update_bot_state(weekly_pnl=0.0)
                    logger.info("Weekly PnL reset (new week)")
            except (ValueError, TypeError):
                pass

        # Update risk manager balance from stored state
        risk.balance = balance

        # C5: Sync balance with actual wallet (non-dry-run only)
        wallet_balance = trader.get_wallet_balance()
        if wallet_balance is not None:
            if abs(wallet_balance - balance) > 1.0:  # >$1 divergence
                logger.warning(
                    "Balance divergence: DB=$%.2f, Wallet=$%.2f (diff=$%.2f). Syncing to wallet.",
                    balance, wallet_balance, wallet_balance - balance,
                )
                balance = wallet_balance
                store.update_bot_state(balance=balance)

        daily_pnl_pct = daily_pnl / balance if balance else 0.0
        weekly_pnl_pct = weekly_pnl / balance if balance else 0.0

        logger.info(
            "=== Scan start | balance=$%.2f | daily=%.2f%% | weekly=%.2f%% | halted=%s ===",
            balance,
            daily_pnl_pct * 100,
            weekly_pnl_pct * 100,
            is_halted,
        )

        open_positions = store.get_open_positions()
        open_positions_count = len(open_positions)

        # Calculate unrealized PnL from stored prices (last scan's current_price)
        unrealized_pnl = 0.0
        for pos in open_positions:
            entry = pos["entry_price"]
            current = pos.get("current_price") or entry
            if entry:
                unrealized_pnl += ((current - entry) / entry) * pos["size_usdc"]
        unrealized_pnl_pct = unrealized_pnl / balance if balance else 0.0

        discord.send(
            f"\U0001f50d **스캔 시작**\n"
            f"잔고: ${balance:.2f} | 오픈 포지션: {open_positions_count}개\n"
            f"일일 PnL: {daily_pnl_pct*100:+.2f}% | 주간 PnL: {weekly_pnl_pct*100:+.2f}%\n"
            f"미실현 PnL: ${unrealized_pnl:+.2f} ({unrealized_pnl_pct*100:+.2f}%)"
        )

        # Check if a previous halt has expired
        if is_halted and state.get("halt_until"):
            try:
                halt_until_dt = datetime.fromisoformat(state["halt_until"])
                if datetime.now(timezone.utc) >= halt_until_dt:
                    logger.info("Halt period expired - resuming trading.")
                    is_halted = False
                    store.update_bot_state(is_halted=0, halt_reason=None, halt_until=None)
                else:
                    logger.warning("Trading halted until %s. Skipping scan.", state["halt_until"])
                    store.update_bot_state(last_scan_at=datetime.now(timezone.utc).isoformat())
                    return
            except (ValueError, TypeError):
                pass

        if is_halted:
            logger.warning("Trading is halted (reason: %s). Skipping scan.", state.get("halt_reason"))
            store.update_bot_state(last_scan_at=datetime.now(timezone.utc).isoformat())
            return

        # ==============================================================
        # Step 2: Check daily/weekly loss limits
        # ==============================================================
        halt_check = risk.should_halt(daily_pnl_pct, weekly_pnl_pct)
        if halt_check["halt"]:
            logger.warning("HALT triggered: %s (until %s)", halt_check["reason"], halt_check["halt_until"])
            store.update_bot_state(
                is_halted=1,
                halt_reason=halt_check["reason"],
                halt_until=halt_check["halt_until"],
            )
            discord.notify_alert(
                reason=halt_check["reason"],
                daily_pnl=daily_pnl,
                daily_pnl_pct=daily_pnl_pct * 100,
                action=f"Trading halted for {halt_check['duration_hours']}h",
                resume=halt_check["halt_until"],
            )
            store.update_bot_state(last_scan_at=datetime.now(timezone.utc).isoformat())
            return

        # ==============================================================
        # Step 3: Fetch market snapshot
        # ==============================================================
        logger.info("Fetching market snapshot ...")
        markets = collector.get_market_snapshot(limit=MARKET_SCAN_LIMIT)
        logger.info("Received %d markets.", len(markets))

        if not markets:
            logger.warning("No markets returned. Ending scan.")
            store.update_bot_state(last_scan_at=datetime.now(timezone.utc).isoformat())
            return

        # Persist snapshots to DB
        for m in markets:
            store.upsert_market(
                market_id=m["market_id"],
                title=m["title"],
                yes_token_id=m["yes_token_id"],
                no_token_id=m["no_token_id"],
                yes_price=m["yes_price"] or 0,
                no_price=m["no_price"] or 0,
                volume_24h=float(m.get("volume_24h", 0) or 0),
                end_date=m.get("end_date"),
            )

        open_pct = store.get_total_open_position_pct()

        # ==============================================================
        # Step 4: Type C scan (Claude CLI) - AI 방향성 베팅 only
        # ==============================================================
        # Filter: basic eligibility (volume, time to resolution, not expired)
        eligible_markets = [
            m for m in markets
            if float(m.get("volume_24h", 0) or 0) >= TYPE_C_MIN_VOLUME_24H
            and 0 < _hours_to_resolution(m.get("end_date")) <= TYPE_C_MAX_HOURS_TO_RESOLUTION
        ]

        # Score and rank, send top N to Claude
        for m in eligible_markets:
            m["_score"] = _market_analyzability_score(m)
        eligible_markets.sort(key=lambda x: x["_score"], reverse=True)
        analyze_markets = eligible_markets[:TYPE_C_MAX_ANALYZE]

        if analyze_markets:
            logger.info(
                "Type C: %d eligible → top %d by score (best=%.2f, worst=%.2f)",
                len(eligible_markets),
                len(analyze_markets),
                analyze_markets[0]["_score"],
                analyze_markets[-1]["_score"],
            )
            type_c_opps = type_c.analyze(analyze_markets)
            logger.info("Type C opportunities found: %d", len(type_c_opps))

            if type_c_opps:
                opp_lines = "\n".join(
                    f"  • {o.get('title', '?')[:40]} | {o.get('direction')} | conf={o.get('confidence')} | edge={o.get('edge_pct')}%"
                    for o in type_c_opps
                )
                discord.send(f"\U0001f4a1 **기회 발견 ({len(type_c_opps)}건)**\n{opp_lines}")
            else:
                discord.send(
                    f"\U0001f50e **AI 분석 완료** — {len(analyze_markets)}개 마켓 분석, 기회 없음"
                )
        else:
            logger.info("No markets qualify for Type C scan (vol >= $%d, hours <= %d).",
                        TYPE_C_MIN_VOLUME_24H, TYPE_C_MAX_HOURS_TO_RESOLUTION)
            type_c_opps = []

        # ==============================================================
        # Step 6: For each Type C opportunity, run through risk gates
        # Step 7: Execute approved trades
        # ==============================================================
        # Build sets for duplicate prevention: market_id + title (fallback)
        current_open = store.get_open_positions()
        open_market_ids = {p["market_id"] for p in current_open}
        open_market_titles: set[str] = set()
        for _mid in open_market_ids:
            _row = store.conn.execute(
                "SELECT title FROM markets WHERE market_id = ?", (_mid,)
            ).fetchone()
            if _row and _row["title"]:
                open_market_titles.add(_row["title"].strip().lower())

        for opp in type_c_opps:
            # Position count limit
            if len(open_market_ids) >= MAX_POSITIONS_COUNT:
                logger.info("Max positions count (%d) reached. Skipping remaining.", MAX_POSITIONS_COUNT)
                discord.send(f"\u26a0\ufe0f **포지션 수 한도 ({MAX_POSITIONS_COUNT}개) 도달** — 추가 매수 중단")
                break
            logger.info(
                "Type C: %s | confidence=%s | edge_pct=%s | direction=%s",
                opp.get("title", opp.get("market_id", "?"))[:50],
                opp.get("confidence"),
                opp.get("edge_pct"),
                opp.get("direction", "?"),
            )

            # Duplicate prevention: skip if already have open position for this market
            # Check both market_id AND title to catch AI returning inconsistent IDs
            market_id_check = opp.get("market_id", "")
            title_check = (opp.get("title", "") or "").strip().lower()
            if market_id_check in open_market_ids:
                logger.info("  Skipped (market_id): already have open position for %s", market_id_check)
                continue
            if title_check and title_check in open_market_titles:
                logger.info("  Skipped (title): already have open position for '%s'", title_check)
                continue

            confidence = float(opp.get("confidence", 0))
            edge_pct = float(opp.get("edge_pct", 0))

            size_pct = MAX_SINGLE_TRADE_PCT
            if confidence >= 90:
                size_pct = MAX_SINGLE_TRADE_TYPE_C_PCT

            gate = risk.check_trade(
                size_pct=size_pct,
                type="C",
                daily_pnl_pct=daily_pnl_pct,
                weekly_pnl_pct=weekly_pnl_pct,
                open_positions_pct=open_pct,
                is_halted=is_halted,
                confidence=confidence,
            )

            if not gate["approved"]:
                logger.info("  Rejected: %s", gate["reason"])
                discord.send(
                    f"\U000026d4 **리스크 거절**: {opp.get('title', '?')[:40]}\n사유: {gate['reason']}"
                )
                continue

            size_usdc = gate["adjusted_size_usdc"]
            adj_pct = gate["adjusted_size_pct"]
            direction = opp.get("direction", "BUY_YES")

            # Determine which token to trade
            market_id = opp.get("market_id", "")
            token_id = opp.get("token_id", "")
            # H4: Claude prompt outputs "current_price", also check "price"
            price = float(opp.get("current_price", 0) or opp.get("price", 0))

            # If token_id/price not directly in opp, look up from snapshot
            if not token_id or not price:
                match = next((m for m in markets if m["market_id"] == market_id), None)
                if match:
                    if direction == "BUY_YES":
                        token_id = match["yes_token_id"]
                        price = match["yes_price"] or 0
                    else:
                        token_id = match["no_token_id"]
                        price = match["no_price"] or 0

            if not token_id or price <= 0:
                logger.warning("  Cannot resolve token/price for %s. Skipping.", market_id)
                continue

            # Add spread premium to ensure immediate fill (cross the ask)
            fill_price = min(price + FILL_PREMIUM, 0.99)
            logger.info(
                "  Approved: $%.2f (%.1f%%) direction=%s | price=%.3f→%.3f (+%.0f¢ premium)",
                size_usdc, adj_pct * 100, direction, price, fill_price, FILL_PREMIUM * 100,
            )

            result = trader.execute_type_c(
                token_id=token_id,
                direction=direction,
                price=fill_price,
                size_usdc=size_usdc,
            )

            if result["status"] == "executed":
                # Binary market hybrid exit:
                # - stop_loss: 투자금 50% 손실 시 (가격 < 진입가 × 50%)
                # - take_profit: 0 (사용 안 함 — 정산 홀드 or 확신도 매도)
                stop_loss_price = fill_price * (1 - STOP_LOSS_CAPITAL_PCT)

                pos_id = store.open_position(
                    market_id=market_id,
                    type="C",
                    direction=direction,
                    entry_price=fill_price,
                    size_usdc=size_usdc,
                    size_pct=adj_pct,
                    take_profit=0,
                    stop_loss=stop_loss_price,
                    confidence=confidence,
                    reasoning=opp.get("reasoning", f"Type C: conf={confidence}, edge={edge_pct:.2%}"),
                )

                # Track open market to prevent duplicates within same scan
                open_market_ids.add(market_id)
                if title_check:
                    open_market_titles.add(title_check)

                order = result.get("order") or {}
                if order.get("order_id"):
                    store.record_order(
                        position_id=pos_id,
                        order_id=order["order_id"],
                        side="BUY",
                        token_id=token_id,
                        price=fill_price,
                        amount=order.get("amount", 0),
                        status=order.get("status", "unknown"),
                    )

                open_pct += adj_pct

                discord.notify_trade(
                    action=direction,
                    market_title=opp.get("title", market_id[:16]),
                    type="C",
                    size_usdc=size_usdc,
                    size_pct=adj_pct * 100,
                    entry_price=price,
                    expected_profit=size_usdc * edge_pct / 100,
                    expected_profit_pct=edge_pct,
                )

                logger.info("  Executed position #%d", pos_id)
            else:
                logger.error("  Execution failed: %s", result.get("error", "unknown"))

        # ==============================================================
        # Step 8: Position monitoring moved to run_monitor() (1-min cycle)
        # ==============================================================

        # ==============================================================
        # Step 10: Hourly / daily reports
        # ==============================================================
        now_utc = datetime.now(timezone.utc)
        if last_scan:
            try:
                last_dt = datetime.fromisoformat(last_scan)
                # Hourly report: crossed an hour boundary
                if last_dt.hour != now_utc.hour:
                    open_positions = store.get_open_positions()
                    open_value = sum(p["size_usdc"] for p in open_positions)
                    discord.notify_hourly(
                        daily_pnl=daily_pnl,
                        daily_pnl_pct=daily_pnl_pct * 100,
                        open_positions=len(open_positions),
                        open_value=open_value,
                        trades_today=0,
                        wins=0,
                        losses=0,
                    )
                    logger.info("Hourly report sent.")
            except (ValueError, TypeError):
                pass

        # ==============================================================
        # Step 11: Update last_scan_at
        # ==============================================================
        store.update_bot_state(last_scan_at=now_utc.isoformat())
        discord.send(
            f"\u2705 **스캔 완료** — 다음 AI 스캔: ~30분 후 | 포지션 모니터: 1분 간격 실행 중"
        )
        logger.info("=== Scan complete ===")

    except Exception:
        logger.exception("Unhandled error in run_scan")
    finally:
        store.close()
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        lock_file.close()


# =========================================================================
# run_monitor  --  1-minute position monitoring cycle
# =========================================================================
def run_monitor() -> None:
    """Check open positions for exit signals and execute sells.

    Lightweight cycle (runs every 1 minute):
    - Fetches current price for each open position only (no full market snapshot)
    - Checks stop-loss, confidence exit, hold-to-settlement
    - Executes sell orders when exit conditions are met
    - Sends Discord alerts on sell events and hourly summaries
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Separate lock file — monitor and scanner can run simultaneously
    lock_path = DB_PATH.parent / "monitor.lock"
    lock_file = open(lock_path, "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        logger.warning("Another monitor instance is running. Skipping.")
        lock_file.close()
        return

    store = PositionStore(str(DB_PATH))
    collector = MarketDataCollector()
    risk = RiskManager(
        balance=INITIAL_BALANCE,
        max_single_pct=MAX_SINGLE_TRADE_PCT,
        max_single_type_c_pct=MAX_SINGLE_TRADE_TYPE_C_PCT,
        max_open_pct=MAX_OPEN_POSITIONS_PCT,
        daily_limit=DAILY_LOSS_LIMIT_PCT,
        weekly_limit=WEEKLY_LOSS_LIMIT_PCT,
    )
    trader = Trader(
        private_key=POLYGON_PRIVATE_KEY,
        wallet_address=POLYMARKET_WALLET_ADDRESS,
        dry_run=DRY_RUN,
        chain_id=CHAIN_ID,
    )
    discord = DiscordReporter(webhook_url=DISCORD_WEBHOOK_URL)

    try:
        # -- Load state -----------------------------------------------
        state = store.get_bot_state()
        balance = state["balance"]
        daily_pnl = state["daily_pnl"]
        weekly_pnl = state["weekly_pnl"]
        is_halted = bool(state["is_halted"])
        risk.balance = balance

        # Check if halt has expired
        if is_halted and state.get("halt_until"):
            try:
                halt_until_dt = datetime.fromisoformat(state["halt_until"])
                if datetime.now(timezone.utc) >= halt_until_dt:
                    is_halted = False
                    store.update_bot_state(is_halted=0, halt_reason=None, halt_until=None)
                    logger.info("Halt period expired — resuming.")
                else:
                    logger.debug("Trading halted until %s. Monitor skipping.", state["halt_until"])
                    store.update_bot_state(last_monitor_at=datetime.now(timezone.utc).isoformat())
                    return
            except (ValueError, TypeError):
                pass

        if is_halted:
            logger.debug("Trading halted. Monitor skipping.")
            store.update_bot_state(last_monitor_at=datetime.now(timezone.utc).isoformat())
            return

        # -- Check halt triggers (daily/weekly loss limits) -----------
        daily_pnl_pct = daily_pnl / balance if balance else 0.0
        weekly_pnl_pct = weekly_pnl / balance if balance else 0.0

        halt_check = risk.should_halt(daily_pnl_pct, weekly_pnl_pct)
        if halt_check["halt"]:
            logger.warning("HALT triggered by monitor: %s", halt_check["reason"])
            store.update_bot_state(
                is_halted=1,
                halt_reason=halt_check["reason"],
                halt_until=halt_check["halt_until"],
            )
            discord.notify_alert(
                reason=halt_check["reason"],
                daily_pnl=daily_pnl,
                daily_pnl_pct=daily_pnl_pct * 100,
                action=f"Trading halted for {halt_check['duration_hours']}h",
                resume=halt_check["halt_until"],
            )
            store.update_bot_state(last_monitor_at=datetime.now(timezone.utc).isoformat())
            return

        # -- Monitor open positions -----------------------------------
        positions = store.get_open_positions()
        if not positions:
            logger.debug("No open positions. Monitor done.")
            store.update_bot_state(last_monitor_at=datetime.now(timezone.utc).isoformat())
            return

        logger.info("Monitoring %d open positions ...", len(positions))

        position_lines = []
        total_unrealized_pnl = 0.0
        closed_count = 0

        for pos in positions:
            pos_id = pos["id"]
            market_id = pos["market_id"]
            entry_price = pos["entry_price"]
            direction = pos.get("direction", "")
            stop_loss = pos["stop_loss"]
            pos_confidence = pos.get("confidence", 0) or 0

            # Look up market info from DB
            market = store.get_market_by_id(market_id)
            if not market:
                logger.debug("  Position #%d: market %s not in DB, skipping.", pos_id, market_id[:8])
                continue

            # Fetch current price via API (lightweight, per-token)
            if pos["type"] == "A":
                yes_price = collector.fetch_price(market["yes_token_id"])
                no_price = collector.fetch_price(market["no_token_id"])
                if yes_price is None or no_price is None:
                    logger.debug("  Position #%d: partial price fetch failure, skipping.", pos_id)
                    continue
                current_price = yes_price + no_price
            elif direction == "BUY_YES":
                current_price = collector.fetch_price(market["yes_token_id"])
            else:
                current_price = collector.fetch_price(market["no_token_id"])

            if current_price is None or current_price <= 0:
                logger.debug("  Position #%d: price fetch returned %s, skipping.", pos_id, current_price)
                continue

            store.update_position_price(pos_id, current_price)

            hours_left = _hours_to_resolution(market.get("end_date"))

            # Determine exit
            if pos["type"] == "A":
                pnl_pct = (current_price - entry_price) / entry_price if entry_price else 0.0
                close_check = {"close": False, "reason": "hold", "pnl_pct": pnl_pct}
            else:
                close_check = risk.should_close_position(
                    entry_price=entry_price,
                    current_price=current_price,
                    stop_loss=stop_loss,
                    hours_to_resolution=hours_left,
                    confidence=pos_confidence,
                    hold_to_settlement_hours=HOLD_TO_SETTLEMENT_DAYS * 24,
                    confidence_exit_buffer=CONFIDENCE_EXIT_BUFFER,
                    confidence_exit_cap=CONFIDENCE_EXIT_CAP,
                )

            if close_check["close"]:
                pnl_pct = close_check["pnl_pct"]
                pnl_usdc = pnl_pct * pos["size_usdc"]

                logger.info(
                    "  Closing position #%d (%s): reason=%s pnl=%.2f%%",
                    pos_id, pos["type"], close_check["reason"], pnl_pct * 100,
                )

                # Execute sell order
                if pos["type"] == "A":
                    # I5: Sell with negative premium for better fill
                    yes_sell_price = max((collector.fetch_price(market["yes_token_id"]) or 0) - FILL_PREMIUM, 0.01)
                    no_sell_price = max((collector.fetch_price(market["no_token_id"]) or 0) - FILL_PREMIUM, 0.01)
                    yes_sell = trader.sell(
                        market["yes_token_id"],
                        pos["size_usdc"] / entry_price if entry_price else 0,
                        yes_sell_price,
                    )
                    no_sell = trader.sell(
                        market["no_token_id"],
                        pos["size_usdc"] / entry_price if entry_price else 0,
                        no_sell_price,
                    )
                    if yes_sell.get("status") == "error" and no_sell.get("status") == "error":
                        logger.error("  Failed to sell both sides of position #%d", pos_id)
                        continue
                else:
                    if direction == "BUY_YES":
                        sell_token = market["yes_token_id"]
                    else:
                        sell_token = market["no_token_id"]

                    amount = pos["size_usdc"] / entry_price if entry_price else 0
                    # I5: Sell with negative premium for better fill
                    sell_price = max(current_price - FILL_PREMIUM, 0.01)
                    sell_result = trader.sell(sell_token, amount, sell_price)
                    if sell_result.get("status") == "error":
                        logger.error("  Failed to sell position #%d: %s", pos_id, sell_result.get("error"))
                        continue

                    # I2: Record sell order in orders table
                    if sell_result.get("order_id"):
                        store.record_order(
                            position_id=pos_id,
                            order_id=sell_result.get("order_id", "unknown"),
                            side="SELL",
                            token_id=sell_token,
                            price=current_price,
                            amount=amount,
                            status=sell_result.get("status", "unknown"),
                        )

                # C1: Atomic balance update to prevent race with scanner
                store.conn.execute("BEGIN IMMEDIATE")
                try:
                    fresh = dict(store.conn.execute("SELECT * FROM bot_state WHERE id = 1").fetchone())
                    new_balance = fresh["balance"] + pnl_usdc
                    new_daily = fresh["daily_pnl"] + pnl_usdc
                    new_weekly = fresh["weekly_pnl"] + pnl_usdc
                    store.conn.execute(
                        "UPDATE positions SET status = ?, pnl = ?, closed_at = ? WHERE id = ?",
                        (close_check["reason"], pnl_usdc, datetime.now(timezone.utc).isoformat(), pos_id),
                    )
                    store.conn.execute(
                        "UPDATE bot_state SET balance = ?, daily_pnl = ?, weekly_pnl = ? WHERE id = 1",
                        (new_balance, new_daily, new_weekly),
                    )
                    store.conn.commit()
                except Exception:
                    store.conn.rollback()
                    raise

                closed_count += 1
                balance = new_balance
                daily_pnl = new_daily
                weekly_pnl = new_weekly

                # I3: Balance depletion guard
                if new_balance <= 0:
                    logger.critical("Balance depleted to $%.2f. Force-halting all trading.", new_balance)
                    store.update_bot_state(is_halted=1, halt_reason="Balance depleted")
                    discord.send("\U0001f6a8 **CRITICAL: 잔고 소진** — 모든 거래 중단")
                    break

                daily_pnl_pct_now = daily_pnl / balance if balance else 0.0
                discord.notify_close(
                    market_title=pos.get("reasoning", market_id)[:60],
                    reason=close_check["reason"],
                    pnl=pnl_usdc,
                    pnl_pct=pnl_pct * 100,
                    daily_pnl=daily_pnl,
                    daily_pnl_pct=daily_pnl_pct_now * 100,
                )
            else:
                pnl_pct = close_check["pnl_pct"]
                pnl_usdc = pnl_pct * pos["size_usdc"]
                total_unrealized_pnl += pnl_usdc
                emoji = "\U0001f7e2" if pnl_pct >= 0 else "\U0001f534"
                title_short = (pos.get("reasoning") or market_id)[:30]
                position_lines.append(
                    f"  {emoji} #{pos_id} {title_short}\n"
                    f"    {pos.get('direction','')} | ${pos['size_usdc']:.2f} | "
                    f"진입 {entry_price:.2f} → 현재 {current_price:.2f} | "
                    f"PnL {pnl_pct*100:+.1f}% (${pnl_usdc:+.2f})"
                )

        # -- Hourly report (only when hour boundary is crossed) -------
        now_utc = datetime.now(timezone.utc)
        last_monitor = state.get("last_monitor_at")
        if last_monitor:
            try:
                last_mon_dt = datetime.fromisoformat(last_monitor)
                if last_mon_dt.hour != now_utc.hour and position_lines:
                    open_positions = store.get_open_positions()
                    open_value = sum(p["size_usdc"] for p in open_positions)
                    discord.notify_hourly(
                        daily_pnl=daily_pnl,
                        daily_pnl_pct=daily_pnl_pct * 100,
                        open_positions=len(open_positions),
                        open_value=open_value,
                        trades_today=0,
                        wins=0,
                        losses=0,
                    )
                    discord.send(
                        f"\U0001f4cb **포지션 현황 ({len(position_lines)}개)**\n"
                        + "\n".join(position_lines)
                    )
                    logger.info("Hourly monitor report sent.")
            except (ValueError, TypeError):
                pass

        store.update_bot_state(last_monitor_at=now_utc.isoformat())

        if closed_count > 0:
            logger.info("Monitor: closed %d position(s).", closed_count)
        else:
            logger.debug("Monitor: all positions holding.")

    except Exception:
        logger.exception("Unhandled error in run_monitor")
    finally:
        store.close()
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        lock_file.close()


# =========================================================================
# __main__
# =========================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Polymarket Arbitrage Bot Scanner")
    parser.add_argument("--init", action="store_true", help="Initialize DB and test API connection")
    parser.add_argument("--dry-run", action="store_true", help="Run scan (DRY_RUN from .env controls trades)")
    parser.add_argument("--monitor", action="store_true", help="Run position monitor (1-min cycle)")
    args = parser.parse_args()

    if args.init:
        init_db()
    elif args.monitor:
        run_monitor()
    else:
        run_scan()
