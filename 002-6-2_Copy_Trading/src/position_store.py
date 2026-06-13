"""SQLite data layer for Copy Trading Bot."""

import sqlite3
from datetime import datetime, timezone, timedelta
from typing import Any, Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class PositionStore:
    def __init__(self, db_path: str = "data/bot.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, timeout=10)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS tracked_wallets (
                wallet_address TEXT PRIMARY KEY,
                nickname TEXT,
                category TEXT,
                specialty TEXT,
                score INTEGER DEFAULT 0,
                win_rate REAL,
                sharpe_ratio REAL,
                hold_time_hours REAL,
                allocation_pct REAL,
                is_active INTEGER DEFAULT 1,
                added_at TEXT,
                last_scored_at TEXT
            );

            CREATE TABLE IF NOT EXISTS copy_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_wallet TEXT,
                source_tx_hash TEXT,
                market_id TEXT,
                token_id TEXT,
                side TEXT,
                source_price REAL,
                copy_price REAL,
                slippage REAL,
                size REAL,
                cost_usd REAL,
                exit_price REAL,
                pnl REAL,
                status TEXT DEFAULT 'open',
                created_at TEXT,
                closed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS bot_state (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS seen_tx_hashes (
                tx_hash TEXT PRIMARY KEY,
                wallet_address TEXT,
                seen_at TEXT
            );
        """)
        self.conn.commit()

    # -- Seen TX Hashes --

    def add_seen_hash(self, tx_hash: str, wallet_address: str = ""):
        self.conn.execute(
            "INSERT OR IGNORE INTO seen_tx_hashes (tx_hash, wallet_address, seen_at) VALUES (?, ?, ?)",
            (tx_hash, wallet_address, _now()),
        )
        self.conn.commit()

    def get_all_seen_hashes(self) -> set[str]:
        rows = self.conn.execute("SELECT tx_hash FROM seen_tx_hashes").fetchall()
        return {r["tx_hash"] for r in rows}

    # -- Wallets --

    def add_wallet(self, address: str, nickname: str = "", category: str = "",
                   specialty: str = "", score: int = 0, allocation_pct: float = 0,
                   win_rate: float = 0, sharpe_ratio: float = 0,
                   hold_time_hours: float = 0):
        self.conn.execute(
            """INSERT OR REPLACE INTO tracked_wallets
               (wallet_address, nickname, category, specialty, score,
                win_rate, sharpe_ratio, hold_time_hours, allocation_pct,
                is_active, added_at, last_scored_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
            (address, nickname, category, specialty, score,
             win_rate, sharpe_ratio, hold_time_hours, allocation_pct,
             _now(), _now()),
        )
        self.conn.commit()

    def get_active_wallets(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM tracked_wallets WHERE is_active = 1"
        ).fetchall()
        return [dict(r) for r in rows]

    def deactivate_wallet(self, address: str):
        self.conn.execute(
            "UPDATE tracked_wallets SET is_active = 0 WHERE wallet_address = ?",
            (address,),
        )
        self.conn.commit()

    # -- Trades --

    def record_trade(self, source_wallet: str, source_tx_hash: str,
                     market_id: str, token_id: str, side: str,
                     source_price: float, copy_price: float,
                     size: float, cost_usd: float) -> int:
        slippage = (copy_price - source_price) / source_price if source_price else 0
        cur = self.conn.execute(
            """INSERT INTO copy_trades
               (source_wallet, source_tx_hash, market_id, token_id, side,
                source_price, copy_price, slippage, size, cost_usd,
                status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)""",
            (source_wallet, source_tx_hash, market_id, token_id, side,
             source_price, copy_price, slippage, size, cost_usd, _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def close_trade(self, trade_id: int, exit_price: float, pnl: float):
        self.conn.execute(
            """UPDATE copy_trades
               SET exit_price = ?, pnl = ?, status = 'closed', closed_at = ?
               WHERE id = ?""",
            (exit_price, pnl, _now(), trade_id),
        )
        self.conn.commit()

    def get_open_trades(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM copy_trades WHERE status = 'open'"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_open_trade_count(self) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) as cnt FROM copy_trades WHERE status = 'open'"
        ).fetchone()
        return row["cnt"]

    def get_daily_pnl(self) -> float:
        today = _today()
        row = self.conn.execute(
            """SELECT COALESCE(SUM(pnl), 0) as total
               FROM copy_trades
               WHERE status = 'closed' AND closed_at LIKE ?""",
            (f"{today}%",),
        ).fetchone()
        return row["total"]

    def get_weekly_pnl(self) -> float:
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        row = self.conn.execute(
            """SELECT COALESCE(SUM(pnl), 0) as total
               FROM copy_trades
               WHERE status = 'closed' AND closed_at >= ?""",
            (week_ago,),
        ).fetchone()
        return row["total"]

    # -- Bot State --

    def set_state(self, key: str, value: str):
        self.conn.execute(
            "INSERT OR REPLACE INTO bot_state (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, _now()),
        )
        self.conn.commit()

    def get_state(self, key: str, default: str = "") -> str:
        row = self.conn.execute(
            "SELECT value FROM bot_state WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else default
