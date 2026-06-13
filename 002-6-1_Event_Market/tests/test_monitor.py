"""Integration tests for run_monitor() — position price monitoring & exit execution."""

import sys
import os
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.position_store import PositionStore


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _setup_db(db_path: str, balance: float = 500.0) -> PositionStore:
    """Create a real PositionStore at db_path with initial bot state."""
    store = PositionStore(db_path)
    store.update_bot_state(balance=balance, daily_pnl=0.0, weekly_pnl=0.0)
    return store


def _insert_market(store: PositionStore, market_id: str, end_date: str | None = None) -> None:
    """Insert a market row so run_monitor() can look it up."""
    store.upsert_market(
        market_id=market_id,
        title=f"Test Market {market_id[:8]}",
        yes_token_id=f"yes-token-{market_id[:8]}",
        no_token_id=f"no-token-{market_id[:8]}",
        yes_price=0.50,
        no_price=0.50,
        volume_24h=10000.0,
        end_date=end_date,
    )


# ---------------------------------------------------------------------------
# Test 1: stop-loss triggers sell
# ---------------------------------------------------------------------------

def test_monitor_stop_loss_triggers_sell(tmp_path):
    """Position at entry 0.80 with stop_loss=0.40 — price drops to 0.35.

    Expected: trader.sell() is called, position is closed in DB.
    """
    from pathlib import Path

    db_path = Path(tmp_path / "test.db")

    # -- Seed real DB --
    store = _setup_db(str(db_path), balance=500.0)
    market_id = "mkt-stop-loss-001"
    # end_date far in the future so hold-to-settlement does NOT apply (>7 days)
    end_date = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    _insert_market(store, market_id, end_date=end_date)

    # Open a Type C position: entry 0.80, stop_loss 0.40
    pos_id = store.open_position(
        market_id=market_id,
        type="C",
        direction="BUY_YES",
        entry_price=0.80,
        size_usdc=50.0,
        size_pct=0.10,
        take_profit=0,
        stop_loss=0.40,
        confidence=85,
        reasoning="Test stop-loss position",
    )
    store.close()

    # -- Run monitor with mocks --
    with patch("src.scanner.DB_PATH", db_path), \
         patch("src.scanner.MarketDataCollector") as MockCollector, \
         patch("src.scanner.Trader") as MockTrader, \
         patch("src.scanner.DiscordReporter") as MockDiscord:

        # collector.fetch_price → 0.35  (below stop_loss of 0.40)
        mock_collector_inst = MockCollector.return_value
        mock_collector_inst.fetch_price.return_value = 0.35

        # trader.sell → success
        mock_trader_inst = MockTrader.return_value
        mock_trader_inst.sell.return_value = {"status": "executed", "order_id": "sell-001"}

        # discord — just a sink
        mock_discord_inst = MockDiscord.return_value

        from src.scanner import run_monitor
        run_monitor()

        # -- Assertions --
        # 1. trader.sell() was called exactly once
        mock_trader_inst.sell.assert_called_once()
        call_args = mock_trader_inst.sell.call_args
        token_id_arg = call_args[0][0]  # first positional arg
        assert token_id_arg == f"yes-token-{market_id[:8]}"

        # 2. Position is closed in DB
        verify_store = PositionStore(str(db_path))
        open_positions = verify_store.get_open_positions()
        assert len(open_positions) == 0, "Position should be closed after stop-loss"

        # Verify the position was closed with stop_loss reason
        row = verify_store.conn.execute(
            "SELECT status, pnl FROM positions WHERE id = ?", (pos_id,)
        ).fetchone()
        assert row["status"] == "stop_loss"
        assert row["pnl"] < 0, "PnL should be negative for stop-loss exit"

        # 3. Discord notification was sent for the close
        mock_discord_inst.notify_close.assert_called_once()

        verify_store.close()


# ---------------------------------------------------------------------------
# Test 2: no positions → exits quickly
# ---------------------------------------------------------------------------

def test_monitor_no_positions_exits_quickly(tmp_path):
    """No open positions in DB.

    Expected: completes without error, no sell calls.
    """
    from pathlib import Path

    db_path = Path(tmp_path / "test.db")

    # -- Seed real DB with no positions --
    store = _setup_db(str(db_path), balance=500.0)
    store.close()

    # -- Run monitor --
    with patch("src.scanner.DB_PATH", db_path), \
         patch("src.scanner.MarketDataCollector") as MockCollector, \
         patch("src.scanner.Trader") as MockTrader, \
         patch("src.scanner.DiscordReporter") as MockDiscord:

        mock_trader_inst = MockTrader.return_value
        mock_collector_inst = MockCollector.return_value

        from src.scanner import run_monitor
        run_monitor()

        # -- Assertions --
        # 1. No sell calls
        mock_trader_inst.sell.assert_not_called()

        # 2. fetch_price should not be called (no positions to check)
        mock_collector_inst.fetch_price.assert_not_called()


# ---------------------------------------------------------------------------
# Test 3: hold to settlement — profitable but within 7-day window
# ---------------------------------------------------------------------------

def test_monitor_hold_to_settlement(tmp_path):
    """Position profitable (entry 0.60, current 0.90), market ends in 3 days.

    With HOLD_TO_SETTLEMENT_DAYS=7, 3 days left is within the hold window.
    Expected: trader.sell() is NOT called, position remains open.
    """
    from pathlib import Path

    db_path = Path(tmp_path / "test.db")

    # -- Seed real DB --
    store = _setup_db(str(db_path), balance=500.0)
    market_id = "mkt-hold-settle-001"
    # end_date 3 days from now → within 7-day hold window
    end_date = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    _insert_market(store, market_id, end_date=end_date)

    pos_id = store.open_position(
        market_id=market_id,
        type="C",
        direction="BUY_YES",
        entry_price=0.60,
        size_usdc=40.0,
        size_pct=0.08,
        take_profit=0,
        stop_loss=0.30,  # stop_loss = 0.60 * 0.50
        confidence=85,
        reasoning="Test hold-to-settlement position",
    )
    store.close()

    # -- Run monitor --
    with patch("src.scanner.DB_PATH", db_path), \
         patch("src.scanner.MarketDataCollector") as MockCollector, \
         patch("src.scanner.Trader") as MockTrader, \
         patch("src.scanner.DiscordReporter") as MockDiscord:

        # collector.fetch_price → 0.90  (profitable, but within settlement window)
        mock_collector_inst = MockCollector.return_value
        mock_collector_inst.fetch_price.return_value = 0.90

        mock_trader_inst = MockTrader.return_value

        from src.scanner import run_monitor
        run_monitor()

        # -- Assertions --
        # 1. trader.sell() should NOT be called (hold to settlement)
        mock_trader_inst.sell.assert_not_called()

        # 2. Position should still be open
        verify_store = PositionStore(str(db_path))
        open_positions = verify_store.get_open_positions()
        assert len(open_positions) == 1, "Position should remain open (hold to settlement)"
        assert open_positions[0]["id"] == pos_id

        # 3. current_price should be updated to 0.90
        assert open_positions[0]["current_price"] == pytest.approx(0.90)

        verify_store.close()
