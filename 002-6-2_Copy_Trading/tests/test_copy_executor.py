# tests/test_copy_executor.py
import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock
from src.copy_executor import CopyExecutor
from src.position_store import PositionStore
from src.risk_manager import RiskManager
from src.discord_reporter import DiscordReporter


@pytest.fixture
def executor():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    store = PositionStore(db_path=path)
    risk = RiskManager(balance=75.0)
    discord = DiscordReporter()
    ex = CopyExecutor(store=store, risk_manager=risk, discord=discord, dry_run=True)
    yield ex
    store.conn.close()
    os.unlink(path)


def test_execute_copy_dry_run(executor):
    signal = {
        "wallet": "0xabc",
        "tx_hash": "0xtx1",
        "market_id": "m1",
        "token_id": "t1",
        "market_title": "Test Market",
        "side": "BUY",
        "price": 0.45,
        "size": 100,
    }
    result = executor.execute_copy(signal)
    assert result["executed"] is True
    assert result["dry_run"] is True
    trades = executor.store.get_open_trades()
    assert len(trades) == 1


def test_block_high_slippage(executor):
    signal = {
        "wallet": "0xabc",
        "tx_hash": "0xtx1",
        "market_id": "m1",
        "token_id": "t1",
        "market_title": "Test Market",
        "side": "BUY",
        "price": 0.45,
        "size": 100,
    }
    # Mock current price way higher than source price
    with patch.object(executor, "_get_current_price", return_value=0.55):
        result = executor.execute_copy(signal)
    assert result["executed"] is False
    assert "slippage" in result["reason"].lower()


def test_block_risk_rejected(executor):
    # Fill up positions to hit max_open_positions (5)
    for i in range(5):
        executor.store.record_trade(f"0x{i}", f"0xt{i}", f"m{i}", f"t{i}", "BUY", 0.4, 0.41, 5, 2.05)

    signal = {
        "wallet": "0xabc",
        "tx_hash": "0xtx6",
        "market_id": "m6",
        "token_id": "t6",
        "market_title": "Test Market",
        "side": "BUY",
        "price": 0.45,
        "size": 100,
    }
    result = executor.execute_copy(signal)
    assert result["executed"] is False


# --- Exit Strategy Tests ---


def test_exit_take_profit(executor):
    """Position at +30% triggers take profit."""
    signal = {
        "wallet": "0xabc", "tx_hash": "0xtx_tp", "market_id": "m1",
        "token_id": "t1", "market_title": "Test", "side": "BUY",
        "price": 0.40, "size": 50,
    }
    executor.execute_copy(signal)
    assert executor.store.get_open_trade_count() == 1

    # entry = 0.40 * 1.02 = 0.408. price 0.55 → +34.8% > 30% TP
    with patch.object(executor, "_get_current_price", return_value=0.55):
        results = executor.check_exits()
    assert len(results) == 1
    assert results[0]["closed"] is True
    assert "TAKE_PROFIT" in results[0]["reason"]
    assert executor.store.get_open_trade_count() == 0


def test_exit_stop_loss(executor):
    """Position at -20% triggers stop loss."""
    signal = {
        "wallet": "0xabc", "tx_hash": "0xtx_sl", "market_id": "m2",
        "token_id": "t2", "market_title": "Test", "side": "BUY",
        "price": 0.50, "size": 50,
    }
    executor.execute_copy(signal)

    # entry = 0.50 * 1.02 = 0.51. price 0.38 → -25.5% < -20% SL
    with patch.object(executor, "_get_current_price", return_value=0.38):
        results = executor.check_exits()
    assert len(results) == 1
    assert results[0]["closed"] is True
    assert "STOP_LOSS" in results[0]["reason"]
    assert results[0]["pnl"] < 0


def test_exit_auto_99c(executor):
    """Position at 99c triggers auto-exit."""
    signal = {
        "wallet": "0xabc", "tx_hash": "0xtx_99", "market_id": "m3",
        "token_id": "t3", "market_title": "Test", "side": "BUY",
        "price": 0.60, "size": 50,
    }
    executor.execute_copy(signal)

    with patch.object(executor, "_get_current_price", return_value=0.99):
        results = executor.check_exits()
    assert len(results) == 1
    assert results[0]["closed"] is True
    assert "AUTO_EXIT" in results[0]["reason"]
    assert results[0]["pnl"] > 0


def test_no_exit_when_in_range(executor):
    """Position within normal range should not exit."""
    signal = {
        "wallet": "0xabc", "tx_hash": "0xtx_ok", "market_id": "m4",
        "token_id": "t4", "market_title": "Test", "side": "BUY",
        "price": 0.50, "size": 50,
    }
    executor.execute_copy(signal)

    # entry = 0.51. price 0.56 → +9.8%, within TP/SL range
    with patch.object(executor, "_get_current_price", return_value=0.56):
        results = executor.check_exits()
    assert len(results) == 0
    assert executor.store.get_open_trade_count() == 1
