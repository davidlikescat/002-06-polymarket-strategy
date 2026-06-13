"""Tests for PositionStore SQLite data layer."""

import os
import sys
import tempfile
import unittest

# Allow running from project root: python tests/test_position_store.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.position_store import PositionStore


class TestPositionStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = PositionStore(self.tmp.name)

    def tearDown(self):
        self.store.close()
        os.unlink(self.tmp.name)

    # ------------------------------------------------------------ #
    #  Initialisation
    # ------------------------------------------------------------ #
    def test_tables_created(self):
        """All five tables should exist after init."""
        cur = self.store.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = sorted(r["name"] for r in cur.fetchall())
        for expected in ["bot_state", "daily_pnl", "markets", "orders", "positions"]:
            self.assertIn(expected, tables)

    def test_bot_state_initialised(self):
        """bot_state row with id=1 should be created on first init."""
        state = self.store.get_bot_state()
        self.assertEqual(state["id"], 1)
        self.assertEqual(state["balance"], 0.0)
        self.assertEqual(state["is_halted"], 0)

    def test_double_init_no_duplicate(self):
        """Re-instantiating on the same DB must not duplicate bot_state."""
        store2 = PositionStore(self.tmp.name)
        rows = store2.execute("SELECT COUNT(*) AS cnt FROM bot_state").fetchone()
        self.assertEqual(rows["cnt"], 1)
        store2.close()

    # ------------------------------------------------------------ #
    #  Bot state
    # ------------------------------------------------------------ #
    def test_update_bot_state(self):
        self.store.update_bot_state(balance=100.0, is_halted=1, halt_reason="drawdown")
        state = self.store.get_bot_state()
        self.assertEqual(state["balance"], 100.0)
        self.assertEqual(state["is_halted"], 1)
        self.assertEqual(state["halt_reason"], "drawdown")

    def test_update_bot_state_no_args(self):
        """Calling with no kwargs should be a no-op."""
        self.store.update_bot_state()
        state = self.store.get_bot_state()
        self.assertEqual(state["balance"], 0.0)

    # ------------------------------------------------------------ #
    #  Positions
    # ------------------------------------------------------------ #
    def test_open_position_returns_id(self):
        pid = self.store.open_position(
            market_id="0xabc",
            type="mispricing",
            direction="yes",
            entry_price=0.45,
            size_usdc=10.0,
            size_pct=5.0,
            take_profit=0.55,
            stop_loss=0.35,
            reasoning="test",
        )
        self.assertIsInstance(pid, int)
        self.assertGreater(pid, 0)

    def test_open_position_defaults(self):
        pid = self.store.open_position(
            market_id="0xabc",
            type="mispricing",
            direction="yes",
            entry_price=0.45,
            size_usdc=10.0,
            size_pct=5.0,
            take_profit=0.55,
            stop_loss=0.35,
        )
        positions = self.store.get_open_positions()
        self.assertEqual(len(positions), 1)
        pos = positions[0]
        self.assertEqual(pos["status"], "open")
        self.assertEqual(pos["pnl"], 0.0)
        self.assertEqual(pos["current_price"], 0.45)
        self.assertIsNotNone(pos["opened_at"])
        self.assertIsNone(pos["closed_at"])

    def test_close_position(self):
        pid = self.store.open_position(
            market_id="0xabc",
            type="mispricing",
            direction="yes",
            entry_price=0.45,
            size_usdc=10.0,
            size_pct=5.0,
            take_profit=0.55,
            stop_loss=0.35,
        )
        self.store.close_position(pid, status="tp_hit", pnl=2.5)

        # Should no longer appear in open positions
        self.assertEqual(len(self.store.get_open_positions()), 0)

        # Verify closed fields
        row = self.store.execute(
            "SELECT * FROM positions WHERE id = ?", (pid,)
        ).fetchone()
        self.assertEqual(row["status"], "tp_hit")
        self.assertAlmostEqual(row["pnl"], 2.5)
        self.assertIsNotNone(row["closed_at"])

    def test_update_position_price(self):
        pid = self.store.open_position(
            market_id="0xabc",
            type="mispricing",
            direction="yes",
            entry_price=0.45,
            size_usdc=10.0,
            size_pct=5.0,
            take_profit=0.55,
            stop_loss=0.35,
        )
        self.store.update_position_price(pid, 0.52)
        pos = self.store.get_open_positions()[0]
        self.assertAlmostEqual(pos["current_price"], 0.52)

    def test_total_open_position_pct(self):
        self.assertEqual(self.store.get_total_open_position_pct(), 0.0)

        self.store.open_position(
            market_id="0x1", type="mispricing", direction="yes",
            entry_price=0.5, size_usdc=10, size_pct=5.0,
            take_profit=0.6, stop_loss=0.4,
        )
        self.store.open_position(
            market_id="0x2", type="mispricing", direction="no",
            entry_price=0.3, size_usdc=20, size_pct=10.0,
            take_profit=0.4, stop_loss=0.2,
        )
        self.assertAlmostEqual(self.store.get_total_open_position_pct(), 15.0)

    # ------------------------------------------------------------ #
    #  Orders
    # ------------------------------------------------------------ #
    def test_record_order(self):
        pid = self.store.open_position(
            market_id="0xabc", type="mispricing", direction="yes",
            entry_price=0.45, size_usdc=10, size_pct=5,
            take_profit=0.55, stop_loss=0.35,
        )
        oid = self.store.record_order(
            position_id=pid,
            order_id="order_123",
            side="BUY",
            token_id="tok_yes",
            price=0.45,
            amount=22.2,
        )
        self.assertIsInstance(oid, int)
        row = self.store.execute(
            "SELECT * FROM orders WHERE id = ?", (oid,)
        ).fetchone()
        self.assertEqual(row["status"], "pending")
        self.assertIsNotNone(row["created_at"])

    # ------------------------------------------------------------ #
    #  Markets
    # ------------------------------------------------------------ #
    def test_upsert_market_insert_and_update(self):
        self.store.upsert_market(
            market_id="0xm1", title="Will X happen?",
            yes_token_id="tok_y", no_token_id="tok_n",
            yes_price=0.6, no_price=0.4,
        )
        markets = self.store.get_cached_markets()
        self.assertEqual(len(markets), 1)
        self.assertEqual(markets[0]["title"], "Will X happen?")

        # Update price
        self.store.upsert_market(
            market_id="0xm1", title="Will X happen?",
            yes_token_id="tok_y", no_token_id="tok_n",
            yes_price=0.7, no_price=0.3, volume_24h=5000.0,
        )
        markets = self.store.get_cached_markets()
        self.assertEqual(len(markets), 1)
        self.assertAlmostEqual(markets[0]["yes_price"], 0.7)
        self.assertAlmostEqual(markets[0]["volume_24h"], 5000.0)

    # ------------------------------------------------------------ #
    #  Daily P&L
    # ------------------------------------------------------------ #
    def test_record_daily_pnl(self):
        self.store.record_daily_pnl(
            date="2026-03-20", total_pnl=5.0,
            total_trades=3, wins=2, losses=1, balance=105.0,
        )
        row = self.store.execute(
            "SELECT * FROM daily_pnl WHERE date = '2026-03-20'"
        ).fetchone()
        self.assertEqual(row["wins"], 2)

        # Upsert same date
        self.store.record_daily_pnl(
            date="2026-03-20", total_pnl=8.0,
            total_trades=5, wins=3, losses=2, balance=108.0,
        )
        row = self.store.execute(
            "SELECT * FROM daily_pnl WHERE date = '2026-03-20'"
        ).fetchone()
        self.assertAlmostEqual(row["total_pnl"], 8.0)
        self.assertEqual(row["total_trades"], 5)


if __name__ == "__main__":
    unittest.main()
