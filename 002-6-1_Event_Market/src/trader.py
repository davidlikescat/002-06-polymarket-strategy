"""Trade execution module for Polymarket Arbitrage Bot.

Handles order creation, submission, and cancellation via the Polymarket CLOB API.
Supports dry-run mode for testing without real funds.
"""

import time
import uuid
from typing import Optional


class Trader:
    """Executes trades on Polymarket via the CLOB API.

    In dry_run mode (default), all orders return mock responses without
    touching the real API. When dry_run=False and a valid private_key is
    provided, orders are signed and submitted through the ClobClient SDK.
    """

    def __init__(
        self,
        private_key: str,
        wallet_address: str,
        dry_run: bool = True,
        chain_id: int = 137,
    ):
        self.private_key = private_key
        self.wallet_address = wallet_address
        self.dry_run = dry_run
        self.chain_id = chain_id
        self.client = None

        if not dry_run and private_key:
            try:
                from py_clob_client.client import ClobClient

                self.client = ClobClient(
                    "https://clob.polymarket.com",
                    key=private_key,
                    chain_id=chain_id,
                    signature_type=1,  # Polymarket proxy wallet
                    funder=wallet_address,
                )
                self.client.set_api_creds(self.client.create_or_derive_api_creds())
            except Exception as e:
                print(f"[Trader] Failed to initialize ClobClient: {e}")
                self.client = None

    # ------------------------------------------------------------------
    # Core order methods
    # ------------------------------------------------------------------

    def buy(self, token_id: str, amount: float, price: float) -> dict:
        """Place a BUY limit order.

        Args:
            token_id: The conditional token ID to buy.
            amount: Number of shares (size).
            price: Limit price per share (0-1).

        Returns:
            Order result dict with order_id, status, and details.
        """
        if self.dry_run:
            return self._mock_order("BUY", token_id, amount, price)

        try:
            from py_clob_client.clob_types import OrderArgs
            from py_clob_client.order_builder.constants import BUY

            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=amount,
                side=BUY,
            )
            resp = self.client.create_and_post_order(order_args)
            return {
                "order_id": resp.get("orderID", resp.get("id", "unknown")),
                "status": "submitted",
                "side": "BUY",
                "token_id": token_id,
                "amount": amount,
                "price": price,
                "response": resp,
                "timestamp": time.time(),
            }
        except Exception as e:
            return {
                "order_id": None,
                "status": "error",
                "side": "BUY",
                "token_id": token_id,
                "amount": amount,
                "price": price,
                "error": str(e),
                "timestamp": time.time(),
            }

    def sell(self, token_id: str, amount: float, price: float) -> dict:
        """Place a SELL limit order.

        Args:
            token_id: The conditional token ID to sell.
            amount: Number of shares (size).
            price: Limit price per share (0-1).

        Returns:
            Order result dict with order_id, status, and details.
        """
        if self.dry_run:
            return self._mock_order("SELL", token_id, amount, price)

        try:
            from py_clob_client.clob_types import OrderArgs
            from py_clob_client.order_builder.constants import SELL

            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=amount,
                side=SELL,
            )
            resp = self.client.create_and_post_order(order_args)
            return {
                "order_id": resp.get("orderID", resp.get("id", "unknown")),
                "status": "submitted",
                "side": "SELL",
                "token_id": token_id,
                "amount": amount,
                "price": price,
                "response": resp,
                "timestamp": time.time(),
            }
        except Exception as e:
            return {
                "order_id": None,
                "status": "error",
                "side": "SELL",
                "token_id": token_id,
                "amount": amount,
                "price": price,
                "error": str(e),
                "timestamp": time.time(),
            }

    def cancel_order(self, order_id: str) -> bool:
        """Cancel an open order.

        Args:
            order_id: The ID of the order to cancel.

        Returns:
            True if cancelled successfully (or dry-run), False on error.
        """
        if self.dry_run:
            print(f"[Trader][DRY_RUN] Cancel order: {order_id}")
            return True

        try:
            self.client.cancel(order_id)
            return True
        except Exception as e:
            print(f"[Trader] Failed to cancel order {order_id}: {e}")
            return False

    # ------------------------------------------------------------------
    # Strategy execution methods
    # ------------------------------------------------------------------

    def execute_type_a(
        self,
        yes_token_id: str,
        no_token_id: str,
        yes_price: float,
        no_price: float,
        size_usdc: float,
    ) -> dict:
        """Execute a Type A arbitrage trade (buy both YES and NO).

        Splits size_usdc equally between YES and NO sides.
        Guaranteed $1.00 payout regardless of outcome when
        yes_price + no_price < 1.0.

        Args:
            yes_token_id: Token ID for the YES outcome.
            no_token_id: Token ID for the NO outcome.
            yes_price: Current YES price.
            no_price: Current NO price.
            size_usdc: Total USDC to deploy (split 50/50).

        Returns:
            Dict with status, individual order results, cost, and expected return.
        """
        try:
            # Equal shares: buy same number of shares on both sides
            # so payout is guaranteed $1 * num_shares regardless of outcome.
            cost_per_pair = yes_price + no_price
            if cost_per_pair <= 0:
                return {
                    "status": "error", "type": "A",
                    "yes_order": None, "no_order": None,
                    "total_cost": 0, "expected_return": 0,
                    "error": "Invalid prices (sum <= 0)",
                    "timestamp": time.time(),
                }

            num_shares = size_usdc / cost_per_pair
            yes_amount = num_shares
            no_amount = num_shares

            yes_order = self.buy(yes_token_id, yes_amount, yes_price)
            no_order = self.buy(no_token_id, no_amount, no_price)

            total_cost = cost_per_pair * num_shares
            # Payout is $1 per share for whichever side wins.
            # With equal shares on both sides, guaranteed return = num_shares.
            expected_return = num_shares

            yes_ok = yes_order.get("status") != "error"
            no_ok = no_order.get("status") != "error"

            if yes_ok and no_ok:
                status = "executed"
            elif yes_ok or no_ok:
                status = "partial"
            else:
                status = "error"

            # C3: If partial, attempt to cancel the successful side
            if status == "partial":
                if yes_ok and not no_ok:
                    self.cancel_order(yes_order.get("order_id", ""))
                elif no_ok and not yes_ok:
                    self.cancel_order(no_order.get("order_id", ""))

            return {
                "status": status,
                "type": "A",
                "yes_order": yes_order,
                "no_order": no_order,
                "total_cost": round(total_cost, 6),
                "expected_return": round(expected_return, 6),
                "edge": round(expected_return - total_cost, 6),
                "num_shares": round(num_shares, 6),
                "timestamp": time.time(),
            }
        except Exception as e:
            return {
                "status": "error",
                "type": "A",
                "yes_order": None,
                "no_order": None,
                "total_cost": 0,
                "expected_return": 0,
                "error": str(e),
                "timestamp": time.time(),
            }

    def execute_type_c(
        self,
        token_id: str,
        direction: str,
        price: float,
        size_usdc: float,
    ) -> dict:
        """Execute a Type C trade (single directional bet based on information edge).

        Args:
            token_id: Token ID to trade.
            direction: "BUY_YES" or "BUY_NO" indicating which side to buy.
            price: Limit price per share.
            size_usdc: Total USDC to deploy.

        Returns:
            Dict with status, order result, cost, and trade details.
        """
        try:
            amount = size_usdc / price if price > 0 else 0

            if direction in ("BUY_YES", "BUY_NO"):
                order = self.buy(token_id, amount, price)
            else:
                return {
                    "status": "error",
                    "type": "C",
                    "order": None,
                    "total_cost": 0,
                    "error": f"Invalid direction: {direction}. Must be 'BUY_YES' or 'BUY_NO'.",
                    "timestamp": time.time(),
                }

            total_cost = price * amount

            return {
                "status": "executed" if order.get("status") != "error" else "error",
                "type": "C",
                "direction": direction,
                "order": order,
                "total_cost": round(total_cost, 6),
                "amount": round(amount, 6),
                "price": price,
                "token_id": token_id,
                "timestamp": time.time(),
            }
        except Exception as e:
            return {
                "status": "error",
                "type": "C",
                "order": None,
                "total_cost": 0,
                "error": str(e),
                "timestamp": time.time(),
            }

    # ------------------------------------------------------------------
    # C5: Wallet balance check
    # ------------------------------------------------------------------

    def get_wallet_balance(self) -> Optional[float]:
        """Fetch the actual USDC.e balance from the Polymarket account.

        Returns USDC balance as float, or None on error / dry-run.
        """
        if self.dry_run:
            return None

        try:
            if self.client and hasattr(self.client, "get_balance"):
                bal = self.client.get_balance()
                return float(bal) if bal is not None else None
        except Exception as e:
            print(f"[Trader] Failed to fetch wallet balance: {e}")
        return None

    # ------------------------------------------------------------------
    # C6: Order fill verification
    # ------------------------------------------------------------------

    def check_order_status(self, order_id: str) -> dict:
        """Check the fill status of a submitted order.

        Returns dict with status ('live', 'filled', 'partial', 'cancelled', 'unknown').
        """
        if self.dry_run:
            return {"order_id": order_id, "status": "filled", "filled_pct": 1.0}

        try:
            if self.client and hasattr(self.client, "get_order"):
                resp = self.client.get_order(order_id)
                return {
                    "order_id": order_id,
                    "status": resp.get("status", "unknown"),
                    "filled_pct": float(resp.get("size_matched", 0)) / float(resp.get("original_size", 1)) if float(resp.get("original_size", 1)) > 0 else 0,
                    "response": resp,
                }
        except Exception as e:
            print(f"[Trader] Failed to check order {order_id}: {e}")
        return {"order_id": order_id, "status": "unknown", "filled_pct": 0}

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _mock_order(self, side: str, token_id: str, amount: float, price: float) -> dict:
        """Generate a mock order response for dry-run mode."""
        order_id = f"dry_run_{uuid.uuid4().hex[:12]}"
        print(
            f"[Trader][DRY_RUN] {side} | token={token_id[:16]}... | "
            f"amount={amount:.4f} | price={price:.4f} | cost={amount * price:.4f}"
        )
        return {
            "order_id": order_id,
            "status": "dry_run",
            "side": side,
            "token_id": token_id,
            "amount": round(amount, 6),
            "price": price,
            "cost": round(amount * price, 6),
            "timestamp": time.time(),
        }
