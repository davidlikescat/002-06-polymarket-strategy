# tests/test_risk_manager.py
from src.risk_manager import RiskManager


def test_approve_valid_trade():
    rm = RiskManager(balance=75.0)
    result = rm.check_trade(size_usd=5.0, price=0.45, daily_pnl=0, weekly_pnl=0, open_count=0)
    assert result["approved"] is True


def test_block_exceeds_single_trade_limit():
    rm = RiskManager(balance=75.0)
    result = rm.check_trade(size_usd=10.0, price=0.45, daily_pnl=0, weekly_pnl=0, open_count=0)
    assert result["approved"] is False
    assert "single trade" in result["reason"].lower()


def test_block_daily_loss_limit():
    rm = RiskManager(balance=75.0)
    result = rm.check_trade(size_usd=5.0, price=0.45, daily_pnl=-10.0, weekly_pnl=-10.0, open_count=0)
    assert result["approved"] is False
    assert "daily" in result["reason"].lower()


def test_block_weekly_loss_limit():
    rm = RiskManager(balance=75.0)
    result = rm.check_trade(size_usd=5.0, price=0.45, daily_pnl=0, weekly_pnl=-16.0, open_count=0)
    assert result["approved"] is False
    assert "weekly" in result["reason"].lower()


def test_block_max_open_positions():
    rm = RiskManager(balance=75.0)
    result = rm.check_trade(size_usd=5.0, price=0.45, daily_pnl=0, weekly_pnl=0, open_count=5)
    assert result["approved"] is False
    assert "position" in result["reason"].lower()


def test_block_price_out_of_range():
    rm = RiskManager(balance=75.0)
    result = rm.check_trade(size_usd=5.0, price=0.02, daily_pnl=0, weekly_pnl=0, open_count=0)
    assert result["approved"] is False
    assert "price" in result["reason"].lower()


def test_block_halted():
    rm = RiskManager(balance=75.0)
    rm.halt("Test halt")
    result = rm.check_trade(size_usd=5.0, price=0.45, daily_pnl=0, weekly_pnl=0, open_count=0)
    assert result["approved"] is False
    assert "halt" in result["reason"].lower()
