"""Copy Executor: replicates trades via CLOB API and manages exits."""

import logging

from src.position_store import PositionStore
from src.risk_manager import RiskManager
from src.discord_reporter import DiscordReporter

logger = logging.getLogger(__name__)


class CopyExecutor:
    def __init__(
        self,
        store: PositionStore,
        risk_manager: RiskManager,
        discord: DiscordReporter,
        dry_run: bool = True,
        private_key: str = "",
        wallet_address: str = "",
        fill_premium: float = 0.02,
        auto_exit_price: float = 0.99,
        max_single_pct: float = 0.08,
        balance: float = 75.0,
        take_profit_pct: float = 0.30,
        stop_loss_pct: float = -0.20,
    ):
        self.store = store
        self.risk_manager = risk_manager
        self.discord = discord
        self.dry_run = dry_run
        self.fill_premium = fill_premium
        self.auto_exit_price = auto_exit_price
        self.max_single_pct = max_single_pct
        self.balance = balance
        self.take_profit_pct = take_profit_pct
        self.stop_loss_pct = stop_loss_pct
        self.client = None

        if not dry_run and private_key:
            try:
                from py_clob_client.client import ClobClient
                self.client = ClobClient(
                    "https://clob.polymarket.com",
                    key=private_key,
                    chain_id=137,
                    signature_type=1,
                    funder=wallet_address,
                )
                self.client.set_api_creds(self.client.create_or_derive_api_creds())
            except Exception as e:
                logger.error(f"ClobClient init failed: {e}")

    def _get_current_price(self, token_id: str) -> float:
        """Fetch current mid price from CLOB API."""
        try:
            import requests
            resp = requests.get(
                f"https://clob.polymarket.com/midpoint",
                params={"token_id": token_id},
                timeout=5,
            )
            resp.raise_for_status()
            data = resp.json()
            return float(data.get("mid", 0))
        except Exception:
            return 0

    def execute_copy(self, signal: dict) -> dict:
        wallet = signal["wallet"]
        source_price = signal["price"]
        token_id = signal["token_id"]
        side = signal["side"]

        # 1. Get current price (returns 0 in dry_run, falls back to formula)
        current_price = self._get_current_price(token_id)
        if current_price == 0:
            # Percentage-based premium to avoid excessive slippage on low-price assets
            current_price = source_price * (1 + self.fill_premium)

        # 2. Slippage check
        slippage = abs(current_price - source_price) / source_price if source_price else 0
        if slippage > 0.05:
            reason = f"Slippage too high: {slippage:.2%}"
            logger.warning(reason)
            return {"executed": False, "reason": reason}

        # 3. Calculate copy size
        max_usd = self.balance * self.max_single_pct
        copy_size_usd = min(max_usd, 5.0)  # MVP: cap at $5 per trade

        # 4. Risk check
        daily_pnl = self.store.get_daily_pnl()
        weekly_pnl = self.store.get_weekly_pnl()
        open_count = self.store.get_open_trade_count()

        risk_result = self.risk_manager.check_trade(
            size_usd=copy_size_usd,
            price=current_price,
            daily_pnl=daily_pnl,
            weekly_pnl=weekly_pnl,
            open_count=open_count,
            slippage=slippage,
        )
        if not risk_result["approved"]:
            logger.warning(f"Risk blocked: {risk_result['reason']}")
            return {"executed": False, "reason": risk_result["reason"]}

        # 5. Execute order
        shares = copy_size_usd / current_price if current_price > 0 else 0

        if self.dry_run:
            logger.info(f"[DRY RUN] COPY {side} {shares:.1f} shares @ {current_price:.4f} = ${copy_size_usd:.2f}")
            order_id = "dry_run_mock"
        else:
            try:
                from py_clob_client.order_builder.constants import BUY, SELL
                from py_clob_client.clob_types import OrderArgs
                order_side = BUY if side == "BUY" else SELL
                order_args = OrderArgs(
                    token_id=token_id,
                    price=current_price,
                    size=shares,
                    side=order_side,
                )
                order = self.client.create_and_post_order(order_args)
                order_id = order.get("orderID", "unknown")
            except Exception as e:
                logger.error(f"Order failed: {e}")
                self.discord.risk_alert(f"Order execution failed: {e}")
                return {"executed": False, "reason": str(e)}

        # 6. Record trade
        trade_id = self.store.record_trade(
            source_wallet=wallet,
            source_tx_hash=signal.get("tx_hash", ""),
            market_id=signal.get("market_id", ""),
            token_id=token_id,
            side=side,
            source_price=source_price,
            copy_price=current_price,
            size=shares,
            cost_usd=copy_size_usd,
        )

        # 7. Discord alert
        self.discord.copy_alert(
            wallet=wallet,
            market=signal.get("market_title", signal.get("market_id", "")),
            side=side,
            price=current_price,
            size=shares,
            cost=copy_size_usd,
        )

        return {
            "executed": True,
            "dry_run": self.dry_run,
            "trade_id": trade_id,
            "order_id": order_id,
            "price": current_price,
            "size": shares,
            "cost": copy_size_usd,
            "slippage": slippage,
        }

    def check_exits(self) -> list[dict]:
        """Check all open positions for exit conditions. Returns list of exit results."""
        open_trades = self.store.get_open_trades()
        if not open_trades:
            return []

        results = []
        for trade in open_trades:
            token_id = trade["token_id"]
            entry_price = trade["copy_price"]
            size = trade["size"]
            trade_id = trade["id"]

            current_price = self._get_current_price(token_id)
            if current_price == 0:
                continue  # Can't determine price, skip

            pnl_pct = (current_price - entry_price) / entry_price if entry_price > 0 else 0
            pnl_usd = (current_price - entry_price) * size

            exit_reason = None

            # Exit condition 1: Auto-exit at 99¢ (market resolving YES)
            if current_price >= self.auto_exit_price:
                exit_reason = f"AUTO_EXIT: price {current_price:.4f} >= {self.auto_exit_price}"

            # Exit condition 2: Take Profit
            elif pnl_pct >= self.take_profit_pct:
                exit_reason = f"TAKE_PROFIT: {pnl_pct:+.1%} (${pnl_usd:+.2f})"

            # Exit condition 3: Stop Loss
            elif pnl_pct <= self.stop_loss_pct:
                exit_reason = f"STOP_LOSS: {pnl_pct:+.1%} (${pnl_usd:+.2f})"

            if exit_reason:
                result = self._execute_exit(trade, current_price, pnl_usd, exit_reason)
                results.append(result)

        return results

    def _execute_exit(self, trade: dict, exit_price: float, pnl_usd: float, reason: str) -> dict:
        """Execute a SELL order to close a position."""
        trade_id = trade["id"]
        token_id = trade["token_id"]
        size = trade["size"]

        logger.info(f"EXIT: trade#{trade_id} {reason}")

        if self.dry_run:
            logger.info(f"[DRY RUN] SELL {size:.1f} shares @ {exit_price:.4f} | P&L: ${pnl_usd:+.2f}")
            order_id = "dry_run_exit"
        else:
            try:
                from py_clob_client.order_builder.constants import SELL
                from py_clob_client.clob_types import OrderArgs
                order_args = OrderArgs(
                    token_id=token_id,
                    price=exit_price,
                    size=size,
                    side=SELL,
                )
                order = self.client.create_and_post_order(order_args)
                order_id = order.get("orderID", "unknown")
            except Exception as e:
                logger.error(f"Exit order failed: {e}")
                self.discord.risk_alert(f"Exit order failed for trade#{trade_id}: {e}")
                return {"closed": False, "trade_id": trade_id, "reason": str(e)}

        # Close in DB
        self.store.close_trade(trade_id, exit_price=exit_price, pnl=pnl_usd)

        # Update balance
        self.balance += pnl_usd

        # Discord alert
        emoji = "\U0001f4b0" if pnl_usd >= 0 else "\U0001f534"
        self.discord.send(
            f"{emoji} **EXIT** | {reason}\n"
            f"Price: {trade['copy_price']:.4f} → {exit_price:.4f}\n"
            f"P&L: ${pnl_usd:+.2f} | Balance: ${self.balance:.2f}"
        )

        return {
            "closed": True,
            "trade_id": trade_id,
            "exit_price": exit_price,
            "pnl": pnl_usd,
            "reason": reason,
            "dry_run": self.dry_run,
        }
