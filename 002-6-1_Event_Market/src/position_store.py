"""SQLite data layer for Polymarket Arbitrage Bot.

Manages markets, positions, orders, daily P&L, and bot state.
"""

import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PositionStore:
    def __init__(self, db_path: str = "data/positions.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, timeout=10)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._create_tables()
        self._migrate()
        self._init_bot_state()

    # ------------------------------------------------------------------ #
    #  Schema
    # ------------------------------------------------------------------ #
    def _create_tables(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS markets (
                market_id   TEXT PRIMARY KEY,
                title       TEXT,
                yes_token_id TEXT,
                no_token_id  TEXT,
                yes_price   REAL,
                no_price    REAL,
                volume_24h  REAL,
                end_date    TEXT,
                updated_at  TEXT
            );

            CREATE TABLE IF NOT EXISTS positions (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                market_id    TEXT,
                type         TEXT,
                direction    TEXT,
                entry_price  REAL,
                current_price REAL,
                size_usdc    REAL,
                size_pct     REAL,
                take_profit  REAL,
                stop_loss    REAL,
                confidence   REAL DEFAULT 0,
                status       TEXT DEFAULT 'open',
                pnl          REAL DEFAULT 0.0,
                reasoning    TEXT,
                opened_at    TEXT,
                closed_at    TEXT
            );

            CREATE TABLE IF NOT EXISTS orders (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                position_id  INTEGER,
                order_id     TEXT,
                side         TEXT,
                token_id     TEXT,
                price        REAL,
                amount       REAL,
                status       TEXT,
                created_at   TEXT,
                filled_at    TEXT
            );

            CREATE TABLE IF NOT EXISTS daily_pnl (
                date         TEXT PRIMARY KEY,
                total_pnl    REAL,
                total_trades INTEGER,
                wins         INTEGER,
                losses       INTEGER,
                balance      REAL
            );

            CREATE TABLE IF NOT EXISTS bot_state (
                id           INTEGER PRIMARY KEY DEFAULT 1,
                balance      REAL,
                daily_pnl    REAL,
                weekly_pnl   REAL,
                is_halted    INTEGER,
                halt_reason  TEXT,
                halt_until   TEXT,
                last_scan_at TEXT
            );
            """
        )
        self.conn.commit()

    def _migrate(self):
        """Add columns that may not exist in older DB schemas."""
        cursor = self.conn.execute("PRAGMA table_info(positions)")
        columns = {row[1] for row in cursor.fetchall()}
        if "confidence" not in columns:
            self.conn.execute("ALTER TABLE positions ADD COLUMN confidence REAL DEFAULT 0")
            self.conn.commit()

        # Add last_monitor_at to bot_state if missing
        cursor = self.conn.execute("PRAGMA table_info(bot_state)")
        bs_columns = {row[1] for row in cursor.fetchall()}
        if "last_monitor_at" not in bs_columns:
            self.conn.execute("ALTER TABLE bot_state ADD COLUMN last_monitor_at TEXT")
            self.conn.commit()

    def _init_bot_state(self):
        row = self.conn.execute("SELECT id FROM bot_state WHERE id = 1").fetchone()
        if row is None:
            self.conn.execute(
                """
                INSERT INTO bot_state (id, balance, daily_pnl, weekly_pnl,
                                       is_halted, halt_reason, halt_until, last_scan_at)
                VALUES (1, 0.0, 0.0, 0.0, 0, NULL, NULL, NULL)
                """
            )
            self.conn.commit()

    # ------------------------------------------------------------------ #
    #  Generic execute
    # ------------------------------------------------------------------ #
    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur

    # ------------------------------------------------------------------ #
    #  Bot state
    # ------------------------------------------------------------------ #
    def get_bot_state(self) -> dict:
        row = self.conn.execute("SELECT * FROM bot_state WHERE id = 1").fetchone()
        return dict(row)

    def update_bot_state(self, **kwargs) -> None:
        if not kwargs:
            return
        set_clause = ", ".join(f"{k} = ?" for k in kwargs)
        values = list(kwargs.values())
        self.conn.execute(
            f"UPDATE bot_state SET {set_clause} WHERE id = 1", values
        )
        self.conn.commit()

    # ------------------------------------------------------------------ #
    #  Positions
    # ------------------------------------------------------------------ #
    def open_position(
        self,
        market_id: str,
        type: str,
        direction: str,
        entry_price: float,
        size_usdc: float,
        size_pct: float,
        take_profit: float,
        stop_loss: float,
        reasoning: str = "",
        confidence: float = 0,
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO positions
                (market_id, type, direction, entry_price, current_price,
                 size_usdc, size_pct, take_profit, stop_loss, confidence,
                 status, pnl, reasoning, opened_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', 0.0, ?, ?)
            """,
            (
                market_id,
                type,
                direction,
                entry_price,
                entry_price,
                size_usdc,
                size_pct,
                take_profit,
                stop_loss,
                confidence,
                reasoning,
                _now(),
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def close_position(self, position_id: int, status: str, pnl: float) -> None:
        self.conn.execute(
            """
            UPDATE positions
               SET status = ?, pnl = ?, closed_at = ?
             WHERE id = ?
            """,
            (status, pnl, _now(), position_id),
        )
        self.conn.commit()

    def get_open_positions(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM positions WHERE status = 'open'"
        ).fetchall()
        return [dict(r) for r in rows]

    def update_position_price(self, position_id: int, current_price: float) -> None:
        self.conn.execute(
            "UPDATE positions SET current_price = ? WHERE id = ?",
            (current_price, position_id),
        )
        self.conn.commit()

    def get_total_open_position_pct(self) -> float:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(size_pct), 0.0) AS total FROM positions WHERE status = 'open'"
        ).fetchone()
        return row["total"]

    # ------------------------------------------------------------------ #
    #  Orders
    # ------------------------------------------------------------------ #
    def record_order(
        self,
        position_id: int,
        order_id: str,
        side: str,
        token_id: str,
        price: float,
        amount: float,
        status: str = "pending",
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO orders
                (position_id, order_id, side, token_id, price, amount,
                 status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (position_id, order_id, side, token_id, price, amount, status, _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    # ------------------------------------------------------------------ #
    #  Markets
    # ------------------------------------------------------------------ #
    def upsert_market(
        self,
        market_id: str,
        title: str,
        yes_token_id: str,
        no_token_id: str,
        yes_price: float,
        no_price: float,
        volume_24h: float = 0.0,
        end_date: Optional[str] = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO markets
                (market_id, title, yes_token_id, no_token_id,
                 yes_price, no_price, volume_24h, end_date, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(market_id) DO UPDATE SET
                title        = excluded.title,
                yes_token_id = excluded.yes_token_id,
                no_token_id  = excluded.no_token_id,
                yes_price    = excluded.yes_price,
                no_price     = excluded.no_price,
                volume_24h   = excluded.volume_24h,
                end_date     = excluded.end_date,
                updated_at   = excluded.updated_at
            """,
            (
                market_id,
                title,
                yes_token_id,
                no_token_id,
                yes_price,
                no_price,
                volume_24h,
                end_date,
                _now(),
            ),
        )
        self.conn.commit()

    def get_cached_markets(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM markets").fetchall()
        return [dict(r) for r in rows]

    def get_market_by_id(self, market_id: str) -> Optional[dict]:
        """Return a single market dict by market_id, or None if not found."""
        row = self.conn.execute(
            "SELECT * FROM markets WHERE market_id = ?", (market_id,)
        ).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------ #
    #  Daily P&L
    # ------------------------------------------------------------------ #
    def record_daily_pnl(
        self,
        date: str,
        total_pnl: float,
        total_trades: int,
        wins: int,
        losses: int,
        balance: float,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO daily_pnl (date, total_pnl, total_trades, wins, losses, balance)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                total_pnl    = excluded.total_pnl,
                total_trades = excluded.total_trades,
                wins         = excluded.wins,
                losses       = excluded.losses,
                balance      = excluded.balance
            """,
            (date, total_pnl, total_trades, wins, losses, balance),
        )
        self.conn.commit()

    # ------------------------------------------------------------------ #
    #  Cleanup
    # ------------------------------------------------------------------ #
    def close(self):
        self.conn.close()
