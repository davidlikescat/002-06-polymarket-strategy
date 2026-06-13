"""Tests for DiscordReporter format methods."""

import sys
import os
import unittest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), ".."),
)

from src.discord_reporter import DiscordReporter


class TestDiscordReporter(unittest.TestCase):
    def setUp(self):
        self.reporter = DiscordReporter()  # no webhook URL -> console only

    def test_format_trade_message(self):
        msg = self.reporter.format_trade_message(
            action="매수",
            market_title="Will BTC hit 100k?",
            type="A",
            size_usdc=50.0,
            size_pct=5.0,
            entry_price=0.45,
            expected_profit=2.5,
            expected_profit_pct=5.0,
        )
        self.assertIn("매수 체결", msg)
        self.assertIn("Will BTC hit 100k?", msg)
        self.assertIn("무위험 차익", msg)
        self.assertIn("$50.00", msg)
        self.assertIn("0.4500", msg)

    def test_format_trade_message_type_b(self):
        msg = self.reporter.format_trade_message(
            action="매수",
            market_title="Test Market",
            type="B",
            size_usdc=100.0,
            size_pct=10.0,
            entry_price=0.60,
        )
        self.assertIn("정보 비대칭", msg)

    def test_format_close_message(self):
        msg = self.reporter.format_close_message(
            market_title="Will ETH merge?",
            reason="stop_loss",
            pnl=-5.0,
            pnl_pct=-2.5,
            daily_pnl=-3.0,
            daily_pnl_pct=-1.5,
        )
        self.assertIn("손절", msg)
        self.assertIn("Will ETH merge?", msg)
        self.assertIn("\U0001f534", msg)  # red emoji for negative pnl

    def test_format_close_message_positive(self):
        msg = self.reporter.format_close_message(
            market_title="Test",
            reason="take_profit",
            pnl=10.0,
            pnl_pct=5.0,
            daily_pnl=8.0,
            daily_pnl_pct=4.0,
        )
        self.assertIn("익절", msg)
        self.assertIn("\U0001f7e2", msg)  # green emoji for positive pnl

    def test_format_hourly_report(self):
        msg = self.reporter.format_hourly_report(
            daily_pnl=12.5,
            daily_pnl_pct=1.25,
            open_positions=3,
            open_value=150.0,
            trades_today=7,
            wins=5,
            losses=2,
        )
        self.assertIn("$+12.50", msg)
        self.assertIn("3개", msg)
        self.assertIn("승 5", msg)
        self.assertIn("패 2", msg)

    def test_format_daily_report(self):
        msg = self.reporter.format_daily_report(
            date="2026-03-20",
            total_pnl=25.0,
            total_pnl_pct=2.5,
            total_trades=12,
            win_rate=66.7,
            best_trade=8.0,
            worst_trade=-3.0,
            cumulative_pnl=100.0,
            cumulative_pnl_pct=10.0,
            balance=1100.0,
        )
        self.assertIn("2026-03-20", msg)
        self.assertIn("$+25.00", msg)
        self.assertIn("66.7%", msg)
        self.assertIn("$1100.00", msg)

    def test_format_alert(self):
        msg = self.reporter.format_alert(
            reason="일일 손실 한도 초과",
            daily_pnl=-50.0,
            daily_pnl_pct=-5.0,
            action="거래 중단",
            resume="내일 09:00",
        )
        self.assertIn("일일 손실 한도 초과", msg)
        self.assertIn("거래 중단", msg)
        self.assertIn("내일 09:00", msg)


if __name__ == "__main__":
    unittest.main()
