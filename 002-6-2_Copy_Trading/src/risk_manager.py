"""Risk Manager for Copy Trading Bot.

Gates every trade: halt check, loss limits, position limits, price range.
"""

from datetime import datetime, timedelta, timezone


class RiskManager:
    def __init__(
        self,
        balance: float = 75.0,
        max_single_pct: float = 0.08,
        max_open_positions: int = 5,
        daily_limit_pct: float = -0.13,
        weekly_limit_pct: float = -0.20,
        price_min: float = 0.05,
        price_max: float = 0.90,
        slippage_limit: float = 0.05,
    ):
        self.balance = balance
        self.max_single_pct = max_single_pct
        self.max_open_positions = max_open_positions
        self.daily_limit_pct = daily_limit_pct
        self.weekly_limit_pct = weekly_limit_pct
        self.price_min = price_min
        self.price_max = price_max
        self.slippage_limit = slippage_limit

        self.halted = False
        self.halt_reason = ""
        self.halt_until = None

    def halt(self, reason: str, hours: int = 24):
        self.halted = True
        self.halt_reason = reason
        self.halt_until = datetime.now(timezone.utc) + timedelta(hours=hours)

    def _check_halt(self) -> bool:
        if not self.halted:
            return False
        if self.halt_until and datetime.now(timezone.utc) > self.halt_until:
            self.halted = False
            self.halt_reason = ""
            self.halt_until = None
            return False
        return True

    def check_trade(
        self,
        size_usd: float,
        price: float,
        daily_pnl: float,
        weekly_pnl: float,
        open_count: int,
        slippage: float = 0,
    ) -> dict:
        # Gate 1: Halt
        if self._check_halt():
            return {"approved": False, "reason": f"HALT: {self.halt_reason}"}

        # Gate 2: Daily loss
        if daily_pnl <= self.balance * self.daily_limit_pct:
            self.halt("Daily loss limit hit")
            return {"approved": False, "reason": f"Daily loss limit: {daily_pnl:.2f}"}

        # Gate 3: Weekly loss
        if weekly_pnl <= self.balance * self.weekly_limit_pct:
            self.halt("Weekly loss limit hit")
            return {"approved": False, "reason": f"Weekly loss limit: {weekly_pnl:.2f}"}

        # Gate 4: Open positions
        if open_count >= self.max_open_positions:
            return {"approved": False, "reason": f"Max open positions: {open_count}/{self.max_open_positions}"}

        # Gate 5: Single trade size
        max_size = self.balance * self.max_single_pct
        if size_usd > max_size:
            return {"approved": False, "reason": f"Single trade too large: ${size_usd:.2f} > ${max_size:.2f}"}

        # Gate 6: Price range
        if price < self.price_min or price > self.price_max:
            return {"approved": False, "reason": f"Price out of range: {price:.2f}"}

        # Gate 7: Slippage
        if slippage > self.slippage_limit:
            return {"approved": False, "reason": f"Slippage too high: {slippage:.2%}"}

        return {"approved": True, "reason": "OK", "max_size": max_size}
