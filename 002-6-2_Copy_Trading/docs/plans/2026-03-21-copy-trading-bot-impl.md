# Copy Trading Bot Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build an end-to-end Polymarket copy trading bot that discovers profitable wallets, monitors their trades via WebSocket/polling, and replicates orders through the CLOB API.

**Architecture:** Pipeline architecture with 8 modules. Wallet Scanner discovers candidates, Wallet Scorer filters them, Trade Monitor detects trades in real-time, Copy Executor replicates via CLOB API, Risk Manager gates every order. SQLite persists state. Discord alerts.

**Tech Stack:** Python 3.11+, py-clob-client, websockets, requests, sqlite3, Flask, python-dotenv

**Design Doc:** `docs/plans/2026-03-21-copy-trading-bot-design.md`

---

## Task 1: Project Scaffold + Config

**Files:**
- Create: `002-6-4_Copy_Trading/requirements.txt`
- Create: `002-6-4_Copy_Trading/.env.example`
- Create: `002-6-4_Copy_Trading/config/__init__.py`
- Create: `002-6-4_Copy_Trading/config/settings.py`
- Create: `002-6-4_Copy_Trading/config/wallets.json`
- Create: `002-6-4_Copy_Trading/src/__init__.py`

**Step 1: Create requirements.txt**

```
py-clob-client>=0.0.1
requests>=2.31.0
python-dotenv>=1.0.0
web3>=6.0.0
eth-account>=0.10.0
websockets>=12.0
flask>=3.0.0
```

**Step 2: Create .env.example**

```
POLYGON_PRIVATE_KEY=
POLYMARKET_WALLET_ADDRESS=
DISCORD_WEBHOOK_URL=
DRY_RUN=true
INITIAL_BALANCE=75
```

**Step 3: Create config/settings.py**

```python
import os
import warnings
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

# --- Polymarket ---
POLYGON_PRIVATE_KEY = os.getenv("POLYGON_PRIVATE_KEY", "")
POLYMARKET_WALLET_ADDRESS = os.getenv("POLYMARKET_WALLET_ADDRESS", "")
CHAIN_ID = 137

# --- API URLs ---
GAMMA_API_URL = "https://gamma-api.polymarket.com"
CLOB_API_URL = "https://clob.polymarket.com"
DATA_API_URL = "https://data-api.polymarket.com"
WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"

# --- Execution ---
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
try:
    INITIAL_BALANCE = float(os.getenv("INITIAL_BALANCE", "75"))
except (ValueError, TypeError):
    INITIAL_BALANCE = 75.0

if not DRY_RUN and not POLYGON_PRIVATE_KEY:
    warnings.warn("DRY_RUN=false but POLYGON_PRIVATE_KEY is empty.", stacklevel=1)

# --- Wallet Scan ---
SCAN_INTERVAL = 21600  # 6 hours
LEADERBOARD_LIMIT = 50
MIN_WALLET_SCORE = 70

# --- Scoring Thresholds ---
MIN_WIN_RATE = 0.60
MIN_SHARPE_RATIO = 1.0
MIN_HOLD_TIME_HOURS = 4.0
MIN_ACCOUNT_AGE_DAYS = 120
MAX_MONTHLY_TRADES = 100
MIN_MONTHLY_TRADES = 10
MIN_ROI_PER_TRADE = 0.02
MIN_GAIN_LOSS_RATIO = 2.0

# --- Copy Execution ---
COPY_MAX_SINGLE_TRADE_PCT = 0.08
COPY_MAX_OPEN_POSITIONS = 5
COPY_SLIPPAGE_LIMIT = 0.05
COPY_PRICE_RANGE_MIN = 0.05
COPY_PRICE_RANGE_MAX = 0.90
FILL_PREMIUM = 0.02
AUTO_EXIT_PRICE = 0.99

# --- Risk Management ---
DAILY_LOSS_LIMIT_PCT = -0.13
WEEKLY_LOSS_LIMIT_PCT = -0.20
WEEKLY_HALT_HOURS = 24
TAKE_PROFIT_PCT = 0.30
STOP_LOSS_PCT = -0.20

# --- 3-5-1 Portfolio ---
GRINDER_PCT = 0.50
SPECIALIST_PCT = 0.30
WHALE_PCT = 0.20

# --- Monitoring ---
MONITOR_POLL_INTERVAL = 10  # seconds (fallback if WebSocket fails)
WS_PING_INTERVAL = 10

# --- Discord ---
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")

# --- Paths ---
BASE_DIR = Path(__file__).parent.parent
DB_PATH = BASE_DIR / "data" / "bot.db"
LOG_DIR = BASE_DIR / "logs"
WALLETS_JSON = BASE_DIR / "config" / "wallets.json"
```

**Step 4: Create config/wallets.json**

```json
{
  "version": 1,
  "updated_at": "",
  "portfolio": {
    "total_budget": 75.0,
    "grinder_pct": 0.50,
    "specialist_pct": 0.30,
    "whale_pct": 0.20
  },
  "wallets": []
}
```

**Step 5: Create empty __init__.py files and directories**

Run:
```bash
mkdir -p 002-6-4_Copy_Trading/{data,logs,tests}
touch 002-6-4_Copy_Trading/config/__init__.py
touch 002-6-4_Copy_Trading/src/__init__.py
touch 002-6-4_Copy_Trading/tests/__init__.py
```

**Step 6: Install dependencies**

Run: `pip install -r 002-6-4_Copy_Trading/requirements.txt`

---

## Task 2: Position Store (SQLite)

**Files:**
- Create: `src/position_store.py`
- Create: `tests/test_position_store.py`

**Step 1: Write failing test**

```python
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
```

**Step 2: Run test to verify it fails**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_position_store.py -v`
Expected: FAIL (ModuleNotFoundError)

**Step 3: Implement position_store.py**

```python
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
        """)
        self.conn.commit()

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
```

**Step 4: Run tests**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_position_store.py -v`
Expected: ALL PASS

---

## Task 3: Risk Manager

**Files:**
- Create: `src/risk_manager.py`
- Create: `tests/test_risk_manager.py`

**Step 1: Write failing test**

```python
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
```

**Step 2: Run to verify fails**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_risk_manager.py -v`

**Step 3: Implement risk_manager.py**

```python
"""Risk Manager for Copy Trading Bot.

Gates every trade: halt check, loss limits, position limits, price range.
"""

from datetime import datetime, timedelta, timezone


class RiskManager:
    def __init__(
        self,
        balance: float = 75.0,
        max_single_pct: float = 0.08,
        max_open_positions: int = 5,
        daily_limit_pct: float = -0.13,
        weekly_limit_pct: float = -0.20,
        price_min: float = 0.05,
        price_max: float = 0.90,
        slippage_limit: float = 0.05,
    ):
        self.balance = balance
        self.max_single_pct = max_single_pct
        self.max_open_positions = max_open_positions
        self.daily_limit_pct = daily_limit_pct
        self.weekly_limit_pct = weekly_limit_pct
        self.price_min = price_min
        self.price_max = price_max
        self.slippage_limit = slippage_limit

        self.halted = False
        self.halt_reason = ""
        self.halt_until = None

    def halt(self, reason: str, hours: int = 24):
        self.halted = True
        self.halt_reason = reason
        self.halt_until = datetime.now(timezone.utc) + timedelta(hours=hours)

    def _check_halt(self) -> bool:
        if not self.halted:
            return False
        if self.halt_until and datetime.now(timezone.utc) > self.halt_until:
            self.halted = False
            self.halt_reason = ""
            self.halt_until = None
            return False
        return True

    def check_trade(
        self,
        size_usd: float,
        price: float,
        daily_pnl: float,
        weekly_pnl: float,
        open_count: int,
        slippage: float = 0,
    ) -> dict:
        # Gate 1: Halt
        if self._check_halt():
            return {"approved": False, "reason": f"HALT: {self.halt_reason}"}

        # Gate 2: Daily loss
        if daily_pnl <= self.balance * self.daily_limit_pct:
            self.halt("Daily loss limit hit")
            return {"approved": False, "reason": f"Daily loss limit: {daily_pnl:.2f}"}

        # Gate 3: Weekly loss
        if weekly_pnl <= self.balance * self.weekly_limit_pct:
            self.halt("Weekly loss limit hit")
            return {"approved": False, "reason": f"Weekly loss limit: {weekly_pnl:.2f}"}

        # Gate 4: Open positions
        if open_count >= self.max_open_positions:
            return {"approved": False, "reason": f"Max open positions: {open_count}/{self.max_open_positions}"}

        # Gate 5: Single trade size
        max_size = self.balance * self.max_single_pct
        if size_usd > max_size:
            return {"approved": False, "reason": f"Single trade too large: ${size_usd:.2f} > ${max_size:.2f}"}

        # Gate 6: Price range
        if price < self.price_min or price > self.price_max:
            return {"approved": False, "reason": f"Price out of range: {price:.2f}"}

        # Gate 7: Slippage
        if slippage > self.slippage_limit:
            return {"approved": False, "reason": f"Slippage too high: {slippage:.2%}"}

        return {"approved": True, "reason": "OK", "max_size": max_size}
```

**Step 4: Run tests**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_risk_manager.py -v`
Expected: ALL PASS

---

## Task 4: Discord Reporter

**Files:**
- Create: `src/discord_reporter.py`

**Step 1: Implement (simple module, test via integration)**

```python
"""Discord webhook reporter for Copy Trading Bot."""

import requests


class DiscordReporter:
    def __init__(self, webhook_url: str = ""):
        self.webhook_url = webhook_url

    def send(self, content: str):
        if not self.webhook_url:
            print(f"[Discord] {content}")
            return
        try:
            requests.post(self.webhook_url, json={"content": content}, timeout=10)
        except Exception as e:
            print(f"[Discord] Webhook error: {e}")
            print(f"[Discord] {content}")

    def copy_alert(self, wallet: str, market: str, side: str,
                   price: float, size: float, cost: float):
        emoji = "\U0001f7e2" if side == "BUY" else "\U0001f534"
        self.send(
            f"{emoji} **COPY {side}**\n"
            f"Source: `{wallet[:10]}...`\n"
            f"Market: {market}\n"
            f"Price: {price:.4f} | Size: {size:.1f} | Cost: ${cost:.2f}"
        )

    def risk_alert(self, reason: str):
        self.send(f"\u26a0\ufe0f **RISK ALERT**\n{reason}")

    def pnl_summary(self, daily: float, weekly: float, open_count: int,
                    total_balance: float):
        self.send(
            f"\U0001f4ca **Daily Summary**\n"
            f"Daily P&L: ${daily:+.2f}\n"
            f"Weekly P&L: ${weekly:+.2f}\n"
            f"Open Positions: {open_count}\n"
            f"Balance: ${total_balance:.2f}"
        )

    def wallet_update(self, action: str, address: str, nickname: str, score: int):
        emoji = "\u2795" if action == "ADD" else "\u2796"
        self.send(
            f"{emoji} **Wallet {action}**\n"
            f"`{address[:10]}...` ({nickname}) | Score: {score}"
        )
```

---

## Task 5: Wallet Scanner

**Files:**
- Create: `src/wallet_scanner.py`
- Create: `tests/test_wallet_scanner.py`

**Step 1: Write failing test**

```python
# tests/test_wallet_scanner.py
from unittest.mock import patch, MagicMock
from src.wallet_scanner import WalletScanner


def _mock_leaderboard_response():
    return [
        {"proxyWallet": "0xaaa", "userName": "trader1", "pnl": 5000, "vol": 100000},
        {"proxyWallet": "0xbbb", "userName": "trader2", "pnl": 3000, "vol": 80000},
    ]


@patch("src.wallet_scanner.requests.get")
def test_fetch_leaderboard(mock_get):
    mock_get.return_value = MagicMock(
        status_code=200,
        json=MagicMock(return_value=_mock_leaderboard_response()),
    )
    scanner = WalletScanner()
    results = scanner.fetch_leaderboard(period="MONTH", order_by="PNL", limit=2)
    assert len(results) == 2
    assert results[0]["proxyWallet"] == "0xaaa"


@patch("src.wallet_scanner.requests.get")
def test_scan_deduplicates(mock_get):
    mock_get.return_value = MagicMock(
        status_code=200,
        json=MagicMock(return_value=_mock_leaderboard_response()),
    )
    scanner = WalletScanner()
    candidates = scanner.scan()
    # Same 2 wallets returned 4 times (4 combos) → deduplicated to 2
    addresses = [c["proxyWallet"] for c in candidates]
    assert len(set(addresses)) == len(addresses)
```

**Step 2: Run to verify fails**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_wallet_scanner.py -v`

**Step 3: Implement wallet_scanner.py**

```python
"""Wallet Scanner: discovers candidate wallets from Polymarket leaderboard."""

import logging
import time
import requests

logger = logging.getLogger(__name__)

# Leaderboard combos to scan
SCAN_COMBOS = [
    {"timePeriod": "MONTH", "orderBy": "PNL"},
    {"timePeriod": "MONTH", "orderBy": "VOL"},
    {"timePeriod": "WEEK", "orderBy": "PNL"},
    {"timePeriod": "ALL", "orderBy": "PNL"},
]


class WalletScanner:
    def __init__(self, data_api_url: str = "https://data-api.polymarket.com"):
        self.data_api_url = data_api_url

    def fetch_leaderboard(
        self,
        period: str = "MONTH",
        order_by: str = "PNL",
        limit: int = 50,
        category: str = "OVERALL",
    ) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.data_api_url}/v1/leaderboard",
                params={
                    "timePeriod": period,
                    "orderBy": order_by,
                    "limit": limit,
                    "category": category,
                },
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Leaderboard fetch failed ({period}/{order_by}): {e}")
            return []

    def scan(self) -> list[dict]:
        seen = set()
        candidates = []
        for combo in SCAN_COMBOS:
            results = self.fetch_leaderboard(
                period=combo["timePeriod"],
                order_by=combo["orderBy"],
            )
            for r in results:
                addr = r.get("proxyWallet", "")
                if addr and addr not in seen:
                    seen.add(addr)
                    candidates.append(r)
            time.sleep(0.5)  # rate limit courtesy
        logger.info(f"Scan complete: {len(candidates)} unique candidates from {len(SCAN_COMBOS)} combos")
        return candidates

    def run_scan_loop(self, interval: int = 21600, scorer=None, store=None, discord=None):
        """Run scan every `interval` seconds. Scores and updates wallets."""
        while True:
            try:
                candidates = self.scan()
                if scorer and store:
                    for c in candidates:
                        addr = c["proxyWallet"]
                        score_result = scorer.score(addr)
                        if score_result and score_result.total_score >= 70:
                            store.add_wallet(
                                address=addr,
                                nickname=c.get("userName", ""),
                                score=score_result.total_score,
                                win_rate=score_result.win_rate,
                                sharpe_ratio=score_result.sharpe_ratio,
                                hold_time_hours=score_result.hold_time_avg,
                            )
                            if discord:
                                discord.wallet_update("ADD", addr, c.get("userName", ""), score_result.total_score)
            except Exception as e:
                logger.error(f"Scan loop error: {e}")
            time.sleep(interval)
```

**Step 4: Run tests**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_wallet_scanner.py -v`
Expected: ALL PASS

---

## Task 6: Wallet Scorer

**Files:**
- Create: `src/wallet_scorer.py`
- Create: `tests/test_wallet_scorer.py`

**Step 1: Write failing test**

```python
# tests/test_wallet_scorer.py
from src.wallet_scorer import WalletScorer, WalletScore


def test_score_from_trades():
    """Test scoring with mock trade data."""
    trades = [
        {"side": "BUY", "price": 0.40, "size": 10, "timestamp": "2026-01-01T00:00:00Z",
         "outcome": "Yes", "conditionId": "c1"},
        {"side": "BUY", "price": 0.30, "size": 15, "timestamp": "2026-01-05T00:00:00Z",
         "outcome": "Yes", "conditionId": "c2"},
        {"side": "BUY", "price": 0.50, "size": 8, "timestamp": "2026-01-10T00:00:00Z",
         "outcome": "No", "conditionId": "c3"},
    ]
    closed = [
        {"realizedPnl": 6.0, "avgPrice": 0.40, "conditionId": "c1",
         "title": "Will X happen?", "timestamp": "2026-01-15T00:00:00Z"},
        {"realizedPnl": 4.5, "avgPrice": 0.30, "conditionId": "c2",
         "title": "Will Y happen?", "timestamp": "2026-01-20T00:00:00Z"},
        {"realizedPnl": -4.0, "avgPrice": 0.50, "conditionId": "c3",
         "title": "Will Z happen?", "timestamp": "2026-01-25T00:00:00Z"},
    ]
    scorer = WalletScorer()
    result = scorer.compute_score(trades=trades, closed_positions=closed, account_age_days=150)
    assert isinstance(result, WalletScore)
    assert 0 <= result.total_score <= 100
    # 2 wins out of 3 = 66.7% win rate
    assert result.win_rate > 0.60


def test_passes_minimum():
    scorer = WalletScorer()
    good = WalletScore(
        win_rate=0.70, sharpe_ratio=1.5, hold_time_avg=8.0,
        account_age_days=200, monthly_trades=30, roi_per_trade=0.05,
        gain_loss_ratio=2.5, category_count=2, liquidity_pct=0.90,
        recent_activity=True, total_score=80,
    )
    assert scorer.passes_minimum(good) is True

    bad = WalletScore(
        win_rate=0.40, sharpe_ratio=0.3, hold_time_avg=1.0,
        account_age_days=10, monthly_trades=200, roi_per_trade=0.005,
        gain_loss_ratio=0.8, category_count=8, liquidity_pct=0.30,
        recent_activity=False, total_score=20,
    )
    assert scorer.passes_minimum(bad) is False
```

**Step 2: Run to verify fails**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_wallet_scorer.py -v`

**Step 3: Implement wallet_scorer.py**

```python
"""Wallet Scorer: evaluates wallets on 10 criteria, produces composite score."""

import logging
import math
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)


@dataclass
class WalletScore:
    win_rate: float = 0
    sharpe_ratio: float = 0
    hold_time_avg: float = 0
    account_age_days: int = 0
    monthly_trades: int = 0
    roi_per_trade: float = 0
    gain_loss_ratio: float = 0
    category_count: int = 0
    liquidity_pct: float = 0
    recent_activity: bool = False
    total_score: int = 0


class WalletScorer:
    def __init__(self, data_api_url: str = "https://data-api.polymarket.com"):
        self.data_api_url = data_api_url

    def fetch_trades(self, wallet: str, limit: int = 500) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.data_api_url}/trades",
                params={"user": wallet, "limit": limit},
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Fetch trades failed for {wallet[:10]}: {e}")
            return []

    def fetch_closed_positions(self, wallet: str, limit: int = 50) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.data_api_url}/closed-positions",
                params={"user": wallet, "limit": limit, "sortBy": "REALIZEDPNL", "sortDirection": "DESC"},
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Fetch closed positions failed for {wallet[:10]}: {e}")
            return []

    def compute_score(
        self,
        trades: list[dict],
        closed_positions: list[dict],
        account_age_days: int = 0,
    ) -> WalletScore:
        if not closed_positions:
            return WalletScore()

        # 1. Win Rate
        wins = sum(1 for p in closed_positions if float(p.get("realizedPnl", 0)) > 0)
        total = len(closed_positions)
        win_rate = wins / total if total else 0

        # 2. Sharpe Ratio (simplified: mean PnL / std PnL)
        pnls = [float(p.get("realizedPnl", 0)) for p in closed_positions]
        mean_pnl = sum(pnls) / len(pnls) if pnls else 0
        variance = sum((x - mean_pnl) ** 2 for x in pnls) / len(pnls) if len(pnls) > 1 else 1
        std_pnl = math.sqrt(variance) if variance > 0 else 1
        sharpe = mean_pnl / std_pnl if std_pnl > 0 else 0

        # 3. Hold Time (placeholder — needs timestamp diff)
        hold_time_avg = 8.0  # default estimate

        # 4. Account Age — passed in
        # 5. Monthly Trades
        monthly_trades = len(trades)  # approximate from fetched batch

        # 6. ROI per Trade
        rois = []
        for p in closed_positions:
            avg_price = float(p.get("avgPrice", 0))
            pnl_val = float(p.get("realizedPnl", 0))
            if avg_price > 0:
                rois.append(pnl_val / (avg_price * 10))  # normalized
        roi_per_trade = sum(rois) / len(rois) if rois else 0

        # 7. Gain/Loss Ratio
        gains = [p for p in pnls if p > 0]
        losses = [abs(p) for p in pnls if p < 0]
        avg_gain = sum(gains) / len(gains) if gains else 0
        avg_loss = sum(losses) / len(losses) if losses else 1
        gl_ratio = avg_gain / avg_loss if avg_loss > 0 else avg_gain

        # 8. Category Focus
        categories = set()
        for p in closed_positions:
            title = p.get("title", "").lower()
            if any(w in title for w in ["trump", "biden", "election", "president"]):
                categories.add("politics")
            elif any(w in title for w in ["bitcoin", "btc", "eth", "crypto"]):
                categories.add("crypto")
            elif any(w in title for w in ["israel", "iran", "war", "strike"]):
                categories.add("geopolitics")
            else:
                categories.add("other")
        category_count = len(categories)

        # 9. Liquidity — assume high if leaderboard trader
        liquidity_pct = 0.85

        # 10. Recent Activity
        recent_activity = len(trades) > 0

        # --- Composite Score (weighted 0-100) ---
        score = 0
        score += min(win_rate / 0.80, 1.0) * 15          # 15% weight
        score += min(max(sharpe, 0) / 2.0, 1.0) * 20     # 20% weight
        score += min(hold_time_avg / 12.0, 1.0) * 10      # 10% weight
        score += min(account_age_days / 365, 1.0) * 5     # 5% weight
        score += (1.0 if 10 <= monthly_trades <= 100 else 0.5) * 5  # 5%
        score += min(max(roi_per_trade, 0) / 0.10, 1.0) * 15  # 15%
        score += min(gl_ratio / 3.0, 1.0) * 15            # 15% weight
        score += (1.0 if category_count <= 3 else 0.3) * 5  # 5%
        score += liquidity_pct * 5                          # 5%
        score += (5 if recent_activity else 0)              # 5%

        return WalletScore(
            win_rate=win_rate,
            sharpe_ratio=round(sharpe, 2),
            hold_time_avg=hold_time_avg,
            account_age_days=account_age_days,
            monthly_trades=monthly_trades,
            roi_per_trade=round(roi_per_trade, 4),
            gain_loss_ratio=round(gl_ratio, 2),
            category_count=category_count,
            liquidity_pct=liquidity_pct,
            recent_activity=recent_activity,
            total_score=round(score),
        )

    def score(self, wallet_address: str) -> Optional[WalletScore]:
        trades = self.fetch_trades(wallet_address)
        closed = self.fetch_closed_positions(wallet_address)
        if not closed:
            return None
        return self.compute_score(trades, closed, account_age_days=180)

    def passes_minimum(self, s: WalletScore) -> bool:
        return (
            s.win_rate >= 0.60
            and s.sharpe_ratio >= 1.0
            and s.hold_time_avg >= 4.0
            and s.account_age_days >= 120
            and s.monthly_trades <= 100
            and s.roi_per_trade >= 0.02
            and s.gain_loss_ratio >= 2.0
            and s.category_count <= 3
            and s.total_score >= 70
        )
```

**Step 4: Run tests**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_wallet_scorer.py -v`
Expected: ALL PASS

---

## Task 7: Copy Executor

**Files:**
- Create: `src/copy_executor.py`
- Create: `tests/test_copy_executor.py`

**Step 1: Write failing test**

```python
# tests/test_copy_executor.py
import os
import tempfile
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


import pytest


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
    # Fill up positions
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
```

**Step 2: Run to verify fails**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_copy_executor.py -v`

**Step 3: Implement copy_executor.py**

```python
"""Copy Executor: replicates trades via CLOB API."""

import logging
from typing import Optional

from src.position_store import PositionStore
from src.risk_manager import RiskManager
from src.discord_reporter import DiscordReporter

logger = logging.getLogger(__name__)


class CopyExecutor:
    def __init__(
        self,
        store: PositionStore,
        risk_manager: RiskManager,
        discord: DiscordReporter,
        dry_run: bool = True,
        private_key: str = "",
        wallet_address: str = "",
        fill_premium: float = 0.02,
        auto_exit_price: float = 0.99,
        max_single_pct: float = 0.08,
        balance: float = 75.0,
    ):
        self.store = store
        self.risk_manager = risk_manager
        self.discord = discord
        self.dry_run = dry_run
        self.fill_premium = fill_premium
        self.auto_exit_price = auto_exit_price
        self.max_single_pct = max_single_pct
        self.balance = balance
        self.client = None

        if not dry_run and private_key:
            try:
                from py_clob_client.client import ClobClient
                self.client = ClobClient(
                    "https://clob.polymarket.com",
                    key=private_key,
                    chain_id=137,
                    signature_type=1,
                    funder=wallet_address,
                )
                self.client.set_api_creds(self.client.create_or_derive_api_creds())
            except Exception as e:
                logger.error(f"ClobClient init failed: {e}")

    def _get_current_price(self, token_id: str) -> float:
        """Fetch current mid price from CLOB API."""
        try:
            import requests
            resp = requests.get(
                f"https://clob.polymarket.com/midpoint",
                params={"token_id": token_id},
                timeout=5,
            )
            resp.raise_for_status()
            data = resp.json()
            return float(data.get("mid", 0))
        except Exception:
            return 0

    def execute_copy(self, signal: dict) -> dict:
        wallet = signal["wallet"]
        source_price = signal["price"]
        token_id = signal["token_id"]
        side = signal["side"]

        # 1. Get current price
        if self.dry_run:
            current_price = source_price + self.fill_premium
        else:
            current_price = self._get_current_price(token_id)
            if current_price == 0:
                current_price = source_price + self.fill_premium

        # 2. Slippage check
        slippage = abs(current_price - source_price) / source_price if source_price else 0
        if slippage > 0.05:
            reason = f"Slippage too high: {slippage:.2%}"
            logger.warning(reason)
            return {"executed": False, "reason": reason}

        # 3. Calculate copy size
        max_usd = self.balance * self.max_single_pct
        copy_size_usd = min(max_usd, 5.0)  # MVP: cap at $5 per trade

        # 4. Risk check
        daily_pnl = self.store.get_daily_pnl()
        weekly_pnl = self.store.get_weekly_pnl()
        open_count = self.store.get_open_trade_count()

        risk_result = self.risk_manager.check_trade(
            size_usd=copy_size_usd,
            price=current_price,
            daily_pnl=daily_pnl,
            weekly_pnl=weekly_pnl,
            open_count=open_count,
            slippage=slippage,
        )
        if not risk_result["approved"]:
            logger.warning(f"Risk blocked: {risk_result['reason']}")
            return {"executed": False, "reason": risk_result["reason"]}

        # 5. Execute order
        shares = copy_size_usd / current_price if current_price > 0 else 0

        if self.dry_run:
            logger.info(f"[DRY RUN] COPY {side} {shares:.1f} shares @ {current_price:.4f} = ${copy_size_usd:.2f}")
            order_id = "dry_run_mock"
        else:
            try:
                from py_clob_client.order_builder.constants import BUY, SELL
                order_side = BUY if side == "BUY" else SELL
                order = self.client.create_and_post_order(
                    token_id=token_id,
                    price=current_price,
                    size=shares,
                    side=order_side,
                )
                order_id = order.get("orderID", "unknown")
            except Exception as e:
                logger.error(f"Order failed: {e}")
                self.discord.risk_alert(f"Order execution failed: {e}")
                return {"executed": False, "reason": str(e)}

        # 6. Record trade
        trade_id = self.store.record_trade(
            source_wallet=wallet,
            source_tx_hash=signal.get("tx_hash", ""),
            market_id=signal.get("market_id", ""),
            token_id=token_id,
            side=side,
            source_price=source_price,
            copy_price=current_price,
            size=shares,
            cost_usd=copy_size_usd,
        )

        # 7. Discord alert
        self.discord.copy_alert(
            wallet=wallet,
            market=signal.get("market_title", signal.get("market_id", "")),
            side=side,
            price=current_price,
            size=shares,
            cost=copy_size_usd,
        )

        return {
            "executed": True,
            "dry_run": self.dry_run,
            "trade_id": trade_id,
            "order_id": order_id,
            "price": current_price,
            "size": shares,
            "cost": copy_size_usd,
            "slippage": slippage,
        }
```

**Step 4: Run tests**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/test_copy_executor.py -v`
Expected: ALL PASS

---

## Task 8: Trade Monitor (Main Entry Point)

**Files:**
- Create: `src/trade_monitor.py`

**Step 1: Implement trade_monitor.py**

This is the main daemon. It uses Data API polling (10s interval) as the primary approach — simpler and more reliable than WebSocket TX hash decoding for MVP.

```python
"""Trade Monitor: polls tracked wallets for new trades and triggers copy execution.

Main entry point for the Copy Trading Bot.

Usage:
    python src/trade_monitor.py              # Start monitoring
    python src/trade_monitor.py --scan-once  # Run one scan cycle then exit
"""

import argparse
import json
import logging
import logging.handlers
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    DB_PATH, DRY_RUN, DISCORD_WEBHOOK_URL, INITIAL_BALANCE,
    LOG_DIR, POLYGON_PRIVATE_KEY, POLYMARKET_WALLET_ADDRESS,
    DATA_API_URL, MONITOR_POLL_INTERVAL, WALLETS_JSON,
    FILL_PREMIUM, AUTO_EXIT_PRICE, COPY_MAX_SINGLE_TRADE_PCT,
)
from src.position_store import PositionStore
from src.risk_manager import RiskManager
from src.copy_executor import CopyExecutor
from src.discord_reporter import DiscordReporter

import requests

logger = logging.getLogger("copy_bot")


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / "copy_bot.log", maxBytes=5_000_000, backupCount=3,
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.addHandler(logging.StreamHandler())
    logger.setLevel(logging.INFO)


def load_tracked_wallets() -> list[dict]:
    """Load wallet list from wallets.json or DB."""
    if WALLETS_JSON.exists():
        with open(WALLETS_JSON) as f:
            data = json.load(f)
            return data.get("wallets", [])
    return []


def fetch_recent_trades(wallet_address: str, limit: int = 5) -> list[dict]:
    """Fetch most recent trades for a wallet from Data API."""
    try:
        resp = requests.get(
            f"{DATA_API_URL}/trades",
            params={"user": wallet_address, "limit": limit, "side": "BUY"},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error(f"Fetch trades failed for {wallet_address[:10]}: {e}")
        return []


class TradeMonitor:
    def __init__(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.store = PositionStore(db_path=str(DB_PATH))
        self.risk = RiskManager(balance=INITIAL_BALANCE)
        self.discord = DiscordReporter(webhook_url=DISCORD_WEBHOOK_URL)
        self.executor = CopyExecutor(
            store=self.store,
            risk_manager=self.risk,
            discord=self.discord,
            dry_run=DRY_RUN,
            private_key=POLYGON_PRIVATE_KEY,
            wallet_address=POLYMARKET_WALLET_ADDRESS,
            fill_premium=FILL_PREMIUM,
            auto_exit_price=AUTO_EXIT_PRICE,
            max_single_pct=COPY_MAX_SINGLE_TRADE_PCT,
            balance=INITIAL_BALANCE,
        )
        # Track last seen trade per wallet to avoid duplicates
        self.last_seen: dict[str, str] = {}  # wallet -> last tx hash

    def check_wallet(self, wallet_config: dict):
        """Check one tracked wallet for new trades."""
        address = wallet_config["address"]
        trades = fetch_recent_trades(address, limit=3)

        for trade in trades:
            tx_hash = trade.get("transactionHash", "")
            if not tx_hash:
                continue

            # Skip already seen trades
            if self.last_seen.get(address) == tx_hash:
                continue

            # New trade detected!
            self.last_seen[address] = tx_hash

            side = trade.get("side", "")
            if side != "BUY":
                continue  # Only copy BUY trades (MVP)

            # Apply wallet-specific filters
            filters = wallet_config.get("filters", {})
            if not filters.get("copy_buy", True):
                continue

            min_size = filters.get("min_trade_size", 0)
            trade_size = float(trade.get("size", 0)) * float(trade.get("price", 0))
            if trade_size < min_size:
                continue

            price = float(trade.get("price", 0))
            price_range = filters.get("price_range", [0.05, 0.90])
            if price < price_range[0] or price > price_range[1]:
                continue

            signal = {
                "wallet": address,
                "tx_hash": tx_hash,
                "market_id": trade.get("conditionId", ""),
                "token_id": trade.get("asset", ""),
                "market_title": trade.get("title", ""),
                "side": side,
                "price": price,
                "size": float(trade.get("size", 0)),
            }

            logger.info(f"SIGNAL: {address[:10]}... {side} {signal['market_title']} @ {price:.4f}")
            result = self.executor.execute_copy(signal)
            logger.info(f"RESULT: executed={result['executed']} {'[DRY RUN]' if result.get('dry_run') else ''}")

    def run(self, poll_interval: int = MONITOR_POLL_INTERVAL):
        """Main monitoring loop."""
        logger.info(f"Copy Trading Bot started | DRY_RUN={DRY_RUN} | Balance=${INITIAL_BALANCE}")
        self.discord.send(f"\U0001f680 **Copy Bot Started** | DRY_RUN={DRY_RUN} | Balance=${INITIAL_BALANCE}")

        while True:
            try:
                wallets = load_tracked_wallets()
                if not wallets:
                    logger.warning("No tracked wallets in wallets.json")
                    time.sleep(poll_interval)
                    continue

                for w in wallets:
                    self.check_wallet(w)
                    time.sleep(1)  # Rate limit between wallets

            except KeyboardInterrupt:
                logger.info("Shutting down...")
                self.discord.send("\U0001f6d1 **Copy Bot Stopped**")
                break
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")

            time.sleep(poll_interval)


def main():
    parser = argparse.ArgumentParser(description="Polymarket Copy Trading Bot")
    parser.add_argument("--scan-once", action="store_true", help="Run one check cycle then exit")
    args = parser.parse_args()

    setup_logging()
    monitor = TradeMonitor()

    if args.scan_once:
        wallets = load_tracked_wallets()
        for w in wallets:
            monitor.check_wallet(w)
        logger.info("Single scan complete.")
    else:
        monitor.run()


if __name__ == "__main__":
    main()
```

---

## Task 9: Dashboard

**Files:**
- Create: `src/dashboard.py`

**Step 1: Implement dashboard.py**

```python
"""Flask dashboard for Copy Trading Bot monitoring."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, render_template_string
from config.settings import DB_PATH, INITIAL_BALANCE
from src.position_store import PositionStore

app = Flask(__name__)

TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<title>Copy Trading Bot</title>
<meta charset="utf-8">
<meta http-equiv="refresh" content="30">
<style>
body { font-family: monospace; background: #0d1117; color: #c9d1d9; padding: 20px; }
h1 { color: #58a6ff; }
table { border-collapse: collapse; width: 100%; margin: 10px 0; }
th, td { border: 1px solid #30363d; padding: 8px; text-align: left; }
th { background: #161b22; }
.positive { color: #3fb950; }
.negative { color: #f85149; }
.card { background: #161b22; border-radius: 8px; padding: 15px; margin: 10px 0; }
</style>
</head>
<body>
<h1>Copy Trading Bot Dashboard</h1>
<div class="card">
<h2>Portfolio</h2>
<p>Balance: ${{ "%.2f"|format(balance) }} | Daily P&L: <span class="{{ 'positive' if daily_pnl >= 0 else 'negative' }}">${{ "%+.2f"|format(daily_pnl) }}</span> | Weekly P&L: <span class="{{ 'positive' if weekly_pnl >= 0 else 'negative' }}">${{ "%+.2f"|format(weekly_pnl) }}</span></p>
<p>Open Positions: {{ open_count }}</p>
</div>
<div class="card">
<h2>Tracked Wallets ({{ wallets|length }})</h2>
<table>
<tr><th>Address</th><th>Nickname</th><th>Category</th><th>Score</th><th>Win Rate</th><th>Sharpe</th></tr>
{% for w in wallets %}
<tr>
<td>{{ w.wallet_address[:10] }}...</td>
<td>{{ w.nickname }}</td>
<td>{{ w.category }}</td>
<td>{{ w.score }}</td>
<td>{{ "%.0f"|format((w.win_rate or 0) * 100) }}%</td>
<td>{{ "%.2f"|format(w.sharpe_ratio or 0) }}</td>
</tr>
{% endfor %}
</table>
</div>
<div class="card">
<h2>Recent Trades</h2>
<table>
<tr><th>Time</th><th>Source</th><th>Side</th><th>Price</th><th>Cost</th><th>P&L</th><th>Status</th></tr>
{% for t in trades %}
<tr>
<td>{{ t.created_at[:19] }}</td>
<td>{{ t.source_wallet[:10] }}...</td>
<td>{{ t.side }}</td>
<td>{{ "%.4f"|format(t.copy_price) }}</td>
<td>${{ "%.2f"|format(t.cost_usd) }}</td>
<td class="{{ 'positive' if (t.pnl or 0) >= 0 else 'negative' }}">${{ "%+.2f"|format(t.pnl or 0) }}</td>
<td>{{ t.status }}</td>
</tr>
{% endfor %}
</table>
</div>
</body>
</html>
"""


@app.route("/")
def index():
    store = PositionStore(db_path=str(DB_PATH))
    wallets = store.get_active_wallets()
    trades = store.conn.execute(
        "SELECT * FROM copy_trades ORDER BY created_at DESC LIMIT 20"
    ).fetchall()
    trades = [dict(t) for t in trades]
    daily_pnl = store.get_daily_pnl()
    weekly_pnl = store.get_weekly_pnl()
    open_count = store.get_open_trade_count()
    store.conn.close()

    return render_template_string(
        TEMPLATE,
        balance=INITIAL_BALANCE,
        daily_pnl=daily_pnl,
        weekly_pnl=weekly_pnl,
        open_count=open_count,
        wallets=wallets,
        trades=trades,
    )


if __name__ == "__main__":
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    app.run(host="0.0.0.0", port=5001, debug=True)
```

---

## Task 10: Integration Test — Full Pipeline DRY_RUN

**Files:**
- Create: `tests/test_integration.py`

**Step 1: Write integration test**

```python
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
            "price": 0.40 + i * 0.05,
            "size": 50,
        }
        pipeline["executor"].execute_copy(signal)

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
        "price": 0.40,
        "size": 50,
    }
    result = pipeline["executor"].execute_copy(signal)
    trade_id = result["trade_id"]

    # Close with profit
    pipeline["store"].close_trade(trade_id, exit_price=0.85, pnl=2.25)
    assert pipeline["store"].get_open_trade_count() == 0
    assert pipeline["store"].get_daily_pnl() == 2.25
```

**Step 2: Run all tests**

Run: `cd 002-6-4_Copy_Trading && python -m pytest tests/ -v`
Expected: ALL PASS

---

## Task Summary

| Task | Module | Dependencies | Est. Lines |
|------|--------|-------------|-----------|
| 1 | Project Scaffold + Config | None | ~100 |
| 2 | Position Store (SQLite) | None | ~150 |
| 3 | Risk Manager | None | ~80 |
| 4 | Discord Reporter | None | ~50 |
| 5 | Wallet Scanner | requests | ~80 |
| 6 | Wallet Scorer | requests | ~150 |
| 7 | Copy Executor | Store, Risk, Discord | ~130 |
| 8 | Trade Monitor (Main) | All above | ~150 |
| 9 | Dashboard | Store, Flask | ~100 |
| 10 | Integration Tests | All above | ~80 |

**Total: ~1,070 lines across 10 tasks**

Build order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 (strict dependency chain)
