# tests/test_integration.py
"""Integration test: full pipeline from signal → execution → storage."""
import os
import tempfile
import pytest
from src.position_store import PositionStore
from src.risk_manager import RiskManager
from src.discord_reporter import DiscordReporter
from src.copy_executor import CopyExecutor


@pytest.fixture
def pipeline():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    store = PositionStore(db_path=path)
    risk = RiskManager(balance=75.0)
    discord = DiscordReporter()  # no webhook = print only
    executor = CopyExecutor(store=store, risk_manager=risk, discord=discord, dry_run=True, balance=75.0)
    yield {"store": store, "risk": risk, "executor": executor}
    store.conn.close()
    os.unlink(path)


def test_full_pipeline_buy(pipeline):
    """Signal → risk check → execute → store → verify."""
    signal = {
        "wallet": "0xabc123",
        "tx_hash": "0xtx001",
        "market_id": "condition_123",
        "token_id": "token_456",
        "market_title": "Will X happen by March?",
        "side": "BUY",
        "price": 0.45,
        "size": 100,
    }
    result = pipeline["executor"].execute_copy(signal)
    assert result["executed"] is True
    assert result["dry_run"] is True

    # Verify stored
    trades = pipeline["store"].get_open_trades()
    assert len(trades) == 1
    assert trades[0]["source_wallet"] == "0xabc123"
    assert trades[0]["side"] == "BUY"
    assert trades[0]["status"] == "open"


def test_pipeline_respects_position_limit(pipeline):
    """Fill 5 positions, 6th should be blocked."""
    for i in range(5):
        signal = {
            "wallet": f"0xw{i}",
            "tx_hash": f"0xtx{i}",
            "market_id": f"m{i}",
            "token_id": f"t{i}",
            "market_title": f"Market {i}",
            "side": "BUY",
            "price": 0.45 + i * 0.05,
            "size": 50,
        }
        result = pipeline["executor"].execute_copy(signal)
        assert result["executed"] is True, f"Trade {i} should succeed but got: {result}"

    # 6th should be blocked
    signal = {
        "wallet": "0xw5",
        "tx_hash": "0xtx5",
        "market_id": "m5",
        "token_id": "t5",
        "market_title": "Market 5",
        "side": "BUY",
        "price": 0.50,
        "size": 50,
    }
    result = pipeline["executor"].execute_copy(signal)
    assert result["executed"] is False


def test_pipeline_close_and_pnl(pipeline):
    """Execute trade, close it, verify P&L."""
    signal = {
        "wallet": "0xabc",
        "tx_hash": "0xtx1",
        "market_id": "m1",
        "token_id": "t1",
        "market_title": "Test",
        "side": "BUY",
        "price": 0.45,
        "size": 50,
    }
    result = pipeline["executor"].execute_copy(signal)
    assert result["executed"] is True, f"Trade should succeed but got: {result}"
    trade_id = result["trade_id"]

    # Close with profit
    pipeline["store"].close_trade(trade_id, exit_price=0.85, pnl=2.25)
    assert pipeline["store"].get_open_trade_count() == 0
    assert pipeline["store"].get_daily_pnl() == 2.25
