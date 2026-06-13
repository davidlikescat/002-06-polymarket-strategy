"""Tests for RiskManager."""

import sys
import os
import unittest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), ".."),
)

from src.risk_manager import RiskManager


class TestRiskManager(unittest.TestCase):
    def setUp(self):
        self.rm = RiskManager(balance=500)

    # ------------------------------------------------------------------
    # check_trade
    # ------------------------------------------------------------------

    def test_passes_normal(self):
        """A small Type A trade within all limits should be approved."""
        result = self.rm.check_trade(
            size_pct=0.04,
            type="A",
            daily_pnl_pct=0.0,
            weekly_pnl_pct=0.0,
            open_positions_pct=0.10,
            is_halted=False,
        )
        self.assertTrue(result["approved"])
        self.assertEqual(result["reason"], "approved")
        self.assertAlmostEqual(result["adjusted_size_pct"], 0.04)
        self.assertAlmostEqual(result["adjusted_size_usdc"], 20.0)

    def test_blocks_daily_limit(self):
        """Trade rejected when daily PnL has hit the -5 % floor."""
        result = self.rm.check_trade(
            size_pct=0.04,
            type="A",
            daily_pnl_pct=-0.05,
            weekly_pnl_pct=0.0,
            open_positions_pct=0.10,
            is_halted=False,
        )
        self.assertFalse(result["approved"])
        self.assertEqual(result["reason"], "Daily loss limit reached")

    def test_blocks_position_limit(self):
        """Trade rejected when adding it would exceed the 30 % open cap."""
        result = self.rm.check_trade(
            size_pct=0.05,
            type="A",
            daily_pnl_pct=0.0,
            weekly_pnl_pct=0.0,
            open_positions_pct=0.26,
            is_halted=False,
        )
        self.assertFalse(result["approved"])
        self.assertEqual(result["reason"], "Open positions limit exceeded")

    def test_caps_size(self):
        """Requested 8 % is capped to the default 5 % single-trade max."""
        result = self.rm.check_trade(
            size_pct=0.08,
            type="A",
            daily_pnl_pct=0.0,
            weekly_pnl_pct=0.0,
            open_positions_pct=0.0,
            is_halted=False,
        )
        self.assertTrue(result["approved"])
        self.assertAlmostEqual(result["adjusted_size_pct"], 0.05)
        self.assertAlmostEqual(result["adjusted_size_usdc"], 25.0)

    def test_type_c_high_confidence_allows_10pct(self):
        """Type C with confidence >= 90 may use up to 10 % per trade."""
        result = self.rm.check_trade(
            size_pct=0.10,
            type="C",
            daily_pnl_pct=0.0,
            weekly_pnl_pct=0.0,
            open_positions_pct=0.0,
            is_halted=False,
            confidence=95,
        )
        self.assertTrue(result["approved"])
        self.assertAlmostEqual(result["adjusted_size_pct"], 0.10)
        self.assertAlmostEqual(result["adjusted_size_usdc"], 50.0)

    # ------------------------------------------------------------------
    # should_close_position (hybrid exit: stop-loss / hold-to-settlement / confidence-exit)
    # ------------------------------------------------------------------

    def test_close_stop_loss(self):
        """Position closed when price drops below stop-loss."""
        result = self.rm.should_close_position(
            entry_price=0.80,
            current_price=0.35,
            stop_loss=0.40,
            hours_to_resolution=500,
        )
        self.assertTrue(result["close"])
        self.assertEqual(result["reason"], "stop_loss")

    def test_hold_to_settlement(self):
        """Position held when within 7 days of settlement (even if profitable)."""
        result = self.rm.should_close_position(
            entry_price=0.60,
            current_price=0.90,
            stop_loss=0.30,
            hours_to_resolution=72,  # 3 days — within 168h (7-day) window
        )
        self.assertFalse(result["close"])
        self.assertEqual(result["reason"], "hold_to_settlement")

    def test_confidence_exit(self):
        """Position sold when price >= (confidence+buffer)/100, market > 7 days out."""
        result = self.rm.should_close_position(
            entry_price=0.60,
            current_price=0.92,
            stop_loss=0.30,
            hours_to_resolution=500,  # > 7 days
            confidence=85,
            confidence_exit_buffer=5,
            confidence_exit_cap=0.95,
        )
        # exit_price = min((85+5)/100, 0.95) = 0.90; current 0.92 >= 0.90
        self.assertTrue(result["close"])
        self.assertEqual(result["reason"], "confidence_exit")

    def test_hold(self):
        """Position held when no exit condition is met (> 7 days, below confidence exit)."""
        result = self.rm.should_close_position(
            entry_price=0.60,
            current_price=0.70,
            stop_loss=0.30,
            hours_to_resolution=500,  # > 7 days
            confidence=85,
            confidence_exit_buffer=5,
            confidence_exit_cap=0.95,
        )
        # exit_price = 0.90; current 0.70 < 0.90 → hold
        self.assertFalse(result["close"])
        self.assertEqual(result["reason"], "hold")

    # ------------------------------------------------------------------
    # should_halt
    # ------------------------------------------------------------------

    def test_halt_daily(self):
        result = self.rm.should_halt(daily_pnl_pct=-0.05, weekly_pnl_pct=-0.03)
        self.assertTrue(result["halt"])
        self.assertEqual(result["duration_hours"], 24)

    def test_halt_weekly(self):
        result = self.rm.should_halt(daily_pnl_pct=-0.05, weekly_pnl_pct=-0.10)
        self.assertTrue(result["halt"])
        self.assertEqual(result["duration_hours"], 48)

    def test_no_halt(self):
        result = self.rm.should_halt(daily_pnl_pct=-0.02, weekly_pnl_pct=-0.04)
        self.assertFalse(result["halt"])


if __name__ == "__main__":
    unittest.main()
