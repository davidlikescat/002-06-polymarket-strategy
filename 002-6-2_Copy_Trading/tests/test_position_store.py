# tests/test_position_store.py
import os
import tempfile
import pytest
from src.position_store import PositionStore


@pytest.fixture
def store():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    s = PositionStore(db_path=path)
    yield s
    s.conn.close()
    os.unlink(path)


def test_add_tracked_wallet(store):
    store.add_wallet("0xabc", nickname="test", category="grinder", score=85)
    wallets = store.get_active_wallets()
    assert len(wallets) == 1
    assert wallets[0]["wallet_address"] == "0xabc"
    assert wallets[0]["score"] == 85


def test_record_copy_trade(store):
    trade_id = store.record_trade(
        source_wallet="0xabc",
        source_tx_hash="0xtx1",
        market_id="m1",
        token_id="t1",
        side="BUY",
        source_price=0.45,
        copy_price=0.46,
        size=10.0,
        cost_usd=4.60,
    )
    assert trade_id > 0
    trades = store.get_open_trades()
    assert len(trades) == 1
    assert trades[0]["side"] == "BUY"


def test_close_trade(store):
    tid = store.record_trade("0xa", "0xt", "m1", "t1", "BUY", 0.40, 0.41, 10, 4.10)
    store.close_trade(tid, exit_price=0.90, pnl=4.90)
    trades = store.get_open_trades()
    assert len(trades) == 0


def test_bot_state(store):
    store.set_state("daily_pnl", "5.25")
    assert store.get_state("daily_pnl") == "5.25"


def test_daily_pnl_tracking(store):
    store.record_trade("0xa", "0xt", "m1", "t1", "BUY", 0.40, 0.41, 10, 4.10)
    store.close_trade(1, exit_price=0.90, pnl=4.90)
    pnl = store.get_daily_pnl()
    assert pnl == 4.90
