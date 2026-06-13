"""Risk Manager for Polymarket Arbitrage Bot.

Enforces position sizing, loss limits, and circuit-breaker halts
to protect capital across all arbitrage types (A, B, C).
"""

from datetime import datetime, timedelta, timezone
from typing import Optional


class RiskManager:
    """Gate-checks every trade and manages position-level exit rules."""

    def __init__(
        self,
        balance: float = 500,
        max_single_pct: float = 0.05,
        max_single_type_c_pct: float = 0.10,
        max_open_pct: float = 0.30,
        daily_limit: float = -0.05,
        weekly_limit: float = -0.10,
    ):
        self.balance = balance
        self.max_single_pct = max_single_pct
        self.max_single_type_c_pct = max_single_type_c_pct
        self.max_open_pct = max_open_pct
        self.daily_limit = daily_limit
        self.weekly_limit = weekly_limit

        self.halted = False
        self.halt_until: Optional[datetime] = None

    # ------------------------------------------------------------------
    # Trade gate
    # ------------------------------------------------------------------

    def check_trade(
        self,
        size_pct: float,
        type: str,
        daily_pnl_pct: float,
        weekly_pnl_pct: float,
        open_positions_pct: float,
        is_halted: bool,
        confidence: float = 0,
    ) -> dict:
        """Evaluate whether a proposed trade should be approved.

        Gates are checked in strict order:
        1. Circuit-breaker halt
        2. Daily loss limit
        3. Weekly loss limit
        4. Open-positions capacity
        5. Per-trade size cap (with Type C / high-confidence override)

        Returns dict with approved, reason, adjusted_size_pct, adjusted_size_usdc.
        """
        # 1. Halt check
        if is_halted:
            return self._reject("Trading is halted")

        # 2. Daily loss limit
        if daily_pnl_pct <= self.daily_limit:
            return self._reject("Daily loss limit reached")

        # 3. Weekly loss limit
        if weekly_pnl_pct <= self.weekly_limit:
            return self._reject("Weekly loss limit reached")

        # 4. Open-positions capacity
        if open_positions_pct + size_pct > self.max_open_pct:
            return self._reject("Open positions limit exceeded")

        # 5. Size cap
        cap = self.max_single_pct
        if type == "C" and confidence >= 90:
            cap = self.max_single_type_c_pct

        adjusted = min(size_pct, cap)

        return {
            "approved": True,
            "reason": "approved",
            "adjusted_size_pct": adjusted,
            "adjusted_size_usdc": round(adjusted * self.balance, 2),
        }

    # ------------------------------------------------------------------
    # Position exit rules
    # ------------------------------------------------------------------

    def should_close_position(
        self,
        entry_price: float,
        current_price: float,
        stop_loss: float,
        hours_to_resolution: float,
        confidence: float = 0,
        hold_to_settlement_hours: float = 168,
        confidence_exit_buffer: int = 5,
        confidence_exit_cap: float = 0.95,
    ) -> dict:
        """Decide whether an open position should be closed.

        Hybrid exit strategy for binary markets:
        1. Stop-loss: 투자금 50% 이상 손실 시 (가격 < 진입가 × 50%)
        2. ≤7일 마감: 정산 홀드 (매도 안 함, $1 or $0)
        3. >7일 마감: (확신도+buffer) 도달 시 매도, 최대 cap (자금 회전 + 추가수익)

        Returns dict with close, reason, pnl_pct.
        """
        pnl_pct = (current_price - entry_price) / entry_price if entry_price else 0.0

        # 1. Stop loss — 가격이 진입가의 50% 이하 (투자금 50% 이상 손실)
        if current_price <= stop_loss:
            return {"close": True, "reason": "stop_loss", "pnl_pct": pnl_pct}

        # 2. 마감까지 7일 이하 → 정산 홀드 (매도 안 함, $1 or $0 자동 정산)
        #    확률 반영 시 홀드가 +EV (역전 확률 매우 낮음 + 스프레드 비용 절약)
        if hours_to_resolution <= hold_to_settlement_hours:
            return {"close": False, "reason": "hold_to_settlement", "pnl_pct": pnl_pct}

        # 3. 마감까지 7일 초과 → (확신도+buffer) 도달 시 매도 (추가 수익 캡처)
        #    예: 확신도 85 + buffer 5 = 0.90에 매도, 최대 0.95
        if confidence > 0:
            exit_price = min((confidence + confidence_exit_buffer) / 100, confidence_exit_cap)
            if current_price >= exit_price:
                return {"close": True, "reason": "confidence_exit", "pnl_pct": pnl_pct}

        return {"close": False, "reason": "hold", "pnl_pct": pnl_pct}

    # ------------------------------------------------------------------
    # Circuit-breaker halt
    # ------------------------------------------------------------------

    def should_halt(
        self, daily_pnl_pct: float, weekly_pnl_pct: float
    ) -> dict:
        """Determine if trading should be halted due to losses.

        - daily_pnl_pct <= -5 % -> halt for 24 h
        - weekly_pnl_pct <= -10 % -> halt for 48 h

        Returns dict with halt, reason, duration_hours, halt_until.
        """
        now = datetime.now(timezone.utc)

        if weekly_pnl_pct <= self.weekly_limit:
            halt_until = now + timedelta(hours=48)
            self.halted = True
            self.halt_until = halt_until
            return {
                "halt": True,
                "reason": "Weekly loss limit breached",
                "duration_hours": 48,
                "halt_until": halt_until.isoformat(),
            }

        if daily_pnl_pct <= self.daily_limit:
            halt_until = now + timedelta(hours=24)
            self.halted = True
            self.halt_until = halt_until
            return {
                "halt": True,
                "reason": "Daily loss limit breached",
                "duration_hours": 24,
                "halt_until": halt_until.isoformat(),
            }

        return {
            "halt": False,
            "reason": "Within limits",
            "duration_hours": 0,
            "halt_until": None,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _reject(reason: str) -> dict:
        return {
            "approved": False,
            "reason": reason,
            "adjusted_size_pct": 0.0,
            "adjusted_size_usdc": 0.0,
        }
