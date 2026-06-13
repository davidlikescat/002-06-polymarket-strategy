# Polymarket 차익거래 봇 구현 계획

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Polymarket 예측시장에서 Type C(정보비대칭) 차익을 완전자동으로 탐지/실행하는 봇 구축 (Type A는 코드 존재하나 비활성)

**Architecture:** launchd가 30분마다 scanner.py를 실행. scanner.py는 Polymarket REST API로 시장 데이터 ~200개를 수집하고, 분석적합성 점수 상위 30개를 Claude CLI(Sonnet, max-turns 5)로 분석. 리스크 게이트 통과 시 py-clob-client로 자동 주문. 결과는 디스코드 웹훅으로 리포트. Flask 대시보드(포트 5050)로 실시간 모니터링.

**Tech Stack:** Python 3.11+, py-clob-client (Polymarket SDK), Claude CLI (Sonnet), SQLite (WAL mode), Flask, requests, python-dotenv, discord webhook

**Base Path:** `/Users/hh/Library/CloudStorage/GoogleDrive-davidlikessangria@gmail.com/My Drive/Python/002_Share_Contents_notion/002-6_Polymarket_Bot`

> **Note:** 이 문서는 최초 구현 계획서로 작성되었으며, 이후 구현 과정에서 설정값과 아키텍처가 변경되었습니다. 아래 코드 스니펫은 실제 코드와 다를 수 있습니다. 정확한 현재 코드는 `src/` 디렉토리를 참조하세요.

---

## Task 1: 프로젝트 스캐폴딩 + 설정

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `config/settings.py`
- Create: `config/__init__.py`
- Create: `src/__init__.py`

**Step 1: 디렉토리 구조 생성**

```bash
mkdir -p config/prompts src data logs launchd tests
touch config/__init__.py src/__init__.py
```

**Step 2: requirements.txt 작성**

```txt
py-clob-client>=0.0.1
requests>=2.31.0
python-dotenv>=1.0.0
web3>=6.0.0
eth-account>=0.10.0
```

**Step 3: .env.example 작성**

```env
# Polymarket
POLYGON_PRIVATE_KEY=your_polygon_wallet_private_key
POLYMARKET_WALLET_ADDRESS=your_wallet_address

# Discord
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/xxx/yyy

# Bot Settings
INITIAL_BALANCE=500
DRY_RUN=true
```

**Step 4: config/settings.py 작성**

```python
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")

# Polymarket
POLYGON_PRIVATE_KEY = os.getenv("POLYGON_PRIVATE_KEY", "")
POLYMARKET_WALLET_ADDRESS = os.getenv("POLYMARKET_WALLET_ADDRESS", "")
CHAIN_ID = 137  # Polygon

# Polymarket API
GAMMA_API_URL = "https://gamma-api.polymarket.com"
CLOB_API_URL = "https://clob.polymarket.com"

# Bot
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
INITIAL_BALANCE = float(os.getenv("INITIAL_BALANCE", "500"))
SCAN_INTERVAL = 1800  # 30 minutes (니치 마켓은 천천히 움직임)
MARKET_CACHE_TTL = 300  # 5 minutes

# Risk Management
MAX_SINGLE_TRADE_PCT = 0.05       # 5%
MAX_SINGLE_TRADE_TYPE_C_PCT = 0.20  # 20% (confidence 90%+)
MAX_OPEN_POSITIONS_PCT = 1.00     # 100%
STOP_LOSS_PCT = -0.08             # -8% per position
DAILY_LOSS_LIMIT_PCT = -0.05      # -5%
WEEKLY_LOSS_LIMIT_PCT = -0.10     # -10%
WEEKLY_HALT_HOURS = 48

# Type A (disabled - kept for reference)
TYPE_A_THRESHOLD = 0.98  # YES + NO < this = opportunity

# Type C - AI Directional Prediction
TYPE_C_MIN_CONFIDENCE = 75
TYPE_C_MIN_EDGE_PCT = 0.05  # 5%
TYPE_C_MIN_VOLUME_24H = 3000  # $3,000
TYPE_C_MAX_HOURS_TO_RESOLUTION = 336  # 14 days
TAKE_PROFIT_CONVERGENCE = 0.70  # 70% edge convergence

# Market Scan
MARKET_SCAN_LIMIT = 200
TYPE_C_MAX_ANALYZE = 30  # Claude에 보낼 최대 마켓 수

# Claude CLI
CLAUDE_CLI_TIMEOUT = 600  # 10 minutes (웹검색 다수 사용 시)
CLAUDE_MODEL = "sonnet"  # 가볍고 기회 발견율 높음

# Discord
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")

# Paths
BASE_DIR = Path(__file__).parent.parent
DB_PATH = BASE_DIR / "data" / "bot.db"
LOG_DIR = BASE_DIR / "logs"
PROMPTS_DIR = Path(__file__).parent / "prompts"
```

**Step 5: pip install 실행**

Run: `pip install -r requirements.txt`

---

## Task 2: SQLite 데이터 레이어 (position_store.py)

**Files:**
- Create: `src/position_store.py`
- Create: `tests/test_position_store.py`

**Step 1: 테스트 작성**

```python
# tests/test_position_store.py
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.position_store import PositionStore

def test_init_creates_tables():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    store = PositionStore(db_path)
    tables = store.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    table_names = {t[0] for t in tables}
    assert "markets" in table_names
    assert "positions" in table_names
    assert "orders" in table_names
    assert "daily_pnl" in table_names
    assert "bot_state" in table_names
    os.unlink(db_path)

def test_bot_state_initialized():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    store = PositionStore(db_path)
    state = store.get_bot_state()
    assert state["is_halted"] == 0
    assert state["daily_pnl"] == 0.0
    os.unlink(db_path)

def test_open_and_close_position():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    store = PositionStore(db_path)
    pos_id = store.open_position(
        market_id="market_123", type="A", direction="BOTH",
        entry_price=0.95, size_usdc=25.0, size_pct=0.05,
        take_profit=1.0, stop_loss=0.92, reasoning="Type A arb"
    )
    assert pos_id > 0
    positions = store.get_open_positions()
    assert len(positions) == 1
    store.close_position(pos_id, status="closed_profit", pnl=1.32)
    positions = store.get_open_positions()
    assert len(positions) == 0
    os.unlink(db_path)

if __name__ == "__main__":
    test_init_creates_tables()
    test_bot_state_initialized()
    test_open_and_close_position()
    print("All tests passed!")
```

**Step 2: 테스트 실행 → 실패 확인**

Run: `python tests/test_position_store.py`
Expected: ImportError

**Step 3: position_store.py 구현**

```python
# src/position_store.py
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class PositionStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def execute(self, sql, params=()):
        return self.conn.execute(sql, params)

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS markets (
                market_id TEXT PRIMARY KEY,
                title TEXT,
                yes_token_id TEXT,
                no_token_id TEXT,
                yes_price REAL,
                no_price REAL,
                volume_24h REAL,
                end_date TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                market_id TEXT,
                type TEXT,
                direction TEXT,
                entry_price REAL,
                current_price REAL,
                size_usdc REAL,
                size_pct REAL,
                take_profit REAL,
                stop_loss REAL,
                status TEXT DEFAULT 'open',
                pnl REAL DEFAULT 0.0,
                reasoning TEXT,
                opened_at TEXT,
                closed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                position_id INTEGER,
                order_id TEXT,
                side TEXT,
                token_id TEXT,
                price REAL,
                amount REAL,
                status TEXT,
                created_at TEXT,
                filled_at TEXT
            );
            CREATE TABLE IF NOT EXISTS daily_pnl (
                date TEXT PRIMARY KEY,
                total_pnl REAL DEFAULT 0.0,
                total_trades INTEGER DEFAULT 0,
                wins INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                balance REAL DEFAULT 0.0
            );
            CREATE TABLE IF NOT EXISTS bot_state (
                id INTEGER PRIMARY KEY DEFAULT 1,
                balance REAL DEFAULT 0.0,
                daily_pnl REAL DEFAULT 0.0,
                weekly_pnl REAL DEFAULT 0.0,
                is_halted INTEGER DEFAULT 0,
                halt_reason TEXT,
                halt_until TEXT,
                last_scan_at TEXT
            );
        """)
        # Initialize bot_state if empty
        row = self.conn.execute("SELECT COUNT(*) FROM bot_state").fetchone()
        if row[0] == 0:
            self.conn.execute(
                "INSERT INTO bot_state (id, balance, daily_pnl, weekly_pnl, is_halted) VALUES (1, 0, 0, 0, 0)"
            )
        self.conn.commit()

    def get_bot_state(self) -> dict:
        row = self.conn.execute("SELECT * FROM bot_state WHERE id=1").fetchone()
        return dict(row)

    def update_bot_state(self, **kwargs):
        sets = ", ".join(f"{k}=?" for k in kwargs)
        vals = list(kwargs.values())
        self.conn.execute(f"UPDATE bot_state SET {sets} WHERE id=1", vals)
        self.conn.commit()

    def open_position(self, market_id, type, direction, entry_price,
                      size_usdc, size_pct, take_profit, stop_loss, reasoning="") -> int:
        now = datetime.now(timezone.utc).isoformat()
        cursor = self.conn.execute(
            """INSERT INTO positions
               (market_id, type, direction, entry_price, current_price,
                size_usdc, size_pct, take_profit, stop_loss, status, reasoning, opened_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)""",
            (market_id, type, direction, entry_price, entry_price,
             size_usdc, size_pct, take_profit, stop_loss, reasoning, now)
        )
        self.conn.commit()
        return cursor.lastrowid

    def close_position(self, position_id, status, pnl):
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "UPDATE positions SET status=?, pnl=?, closed_at=? WHERE id=?",
            (status, pnl, now, position_id)
        )
        self.conn.commit()

    def get_open_positions(self) -> list:
        rows = self.conn.execute(
            "SELECT * FROM positions WHERE status='open'"
        ).fetchall()
        return [dict(r) for r in rows]

    def update_position_price(self, position_id, current_price):
        self.conn.execute(
            "UPDATE positions SET current_price=? WHERE id=?",
            (current_price, position_id)
        )
        self.conn.commit()

    def record_order(self, position_id, order_id, side, token_id, price, amount, status) -> int:
        now = datetime.now(timezone.utc).isoformat()
        cursor = self.conn.execute(
            """INSERT INTO orders
               (position_id, order_id, side, token_id, price, amount, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (position_id, order_id, side, token_id, price, amount, status, now)
        )
        self.conn.commit()
        return cursor.lastrowid

    def upsert_market(self, market_id, title, yes_token_id, no_token_id,
                      yes_price, no_price, volume_24h, end_date):
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """INSERT OR REPLACE INTO markets
               (market_id, title, yes_token_id, no_token_id,
                yes_price, no_price, volume_24h, end_date, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (market_id, title, yes_token_id, no_token_id,
             yes_price, no_price, volume_24h, end_date, now)
        )
        self.conn.commit()

    def get_cached_markets(self) -> list:
        rows = self.conn.execute("SELECT * FROM markets").fetchall()
        return [dict(r) for r in rows]

    def get_total_open_position_pct(self) -> float:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(size_pct), 0) FROM positions WHERE status='open'"
        ).fetchone()
        return row[0]

    def record_daily_pnl(self, date, total_pnl, total_trades, wins, losses, balance):
        self.conn.execute(
            """INSERT OR REPLACE INTO daily_pnl
               (date, total_pnl, total_trades, wins, losses, balance)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (date, total_pnl, total_trades, wins, losses, balance)
        )
        self.conn.commit()
```

**Step 4: 테스트 실행 → 통과 확인**

Run: `python tests/test_position_store.py`
Expected: "All tests passed!"

---

## Task 3: 시장 데이터 수집 (market_data.py)

**Files:**
- Create: `src/market_data.py`
- Create: `tests/test_market_data.py`

**Step 1: 테스트 작성**

```python
# tests/test_market_data.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.market_data import MarketDataCollector

def test_fetch_active_markets():
    """실제 Polymarket API 호출 (인증 불필요)"""
    collector = MarketDataCollector()
    markets = collector.fetch_active_markets(limit=5)
    assert len(markets) > 0
    first = markets[0]
    assert "condition_id" in first or "id" in first
    print(f"Fetched {len(markets)} markets")
    print(f"First market: {first.get('question', first.get('title', 'N/A'))}")

def test_fetch_prices():
    """실제 CLOB API 호출"""
    collector = MarketDataCollector()
    markets = collector.fetch_active_markets(limit=1)
    if markets:
        market = markets[0]
        tokens = market.get("tokens", [])
        if tokens:
            token_id = tokens[0].get("token_id", "")
            if token_id:
                price = collector.fetch_price(token_id)
                assert price is not None
                print(f"Token price: {price}")

if __name__ == "__main__":
    test_fetch_active_markets()
    test_fetch_prices()
    print("All tests passed!")
```

**Step 2: 테스트 실행 → 실패 확인**

Run: `python tests/test_market_data.py`
Expected: ImportError

**Step 3: market_data.py 구현**

```python
# src/market_data.py
import requests
import time
from typing import Optional


class MarketDataCollector:
    def __init__(self):
        self.gamma_url = "https://gamma-api.polymarket.com"
        self.clob_url = "https://clob.polymarket.com"
        self._market_cache = []
        self._cache_time = 0
        self._cache_ttl = 300  # 5 minutes

    def fetch_active_markets(self, limit=100) -> list:
        """Gamma API에서 활성 마켓 목록 조회"""
        now = time.time()
        if self._market_cache and (now - self._cache_time) < self._cache_ttl:
            return self._market_cache[:limit]

        try:
            resp = requests.get(
                f"{self.gamma_url}/markets",
                params={
                    "active": "true",
                    "closed": "false",
                    "limit": limit,
                    "order": "volume24hr",
                    "ascending": "false",
                },
                timeout=15,
            )
            resp.raise_for_status()
            self._market_cache = resp.json()
            self._cache_time = now
            return self._market_cache[:limit]
        except Exception as e:
            print(f"[MarketData] fetch_active_markets error: {e}")
            return self._market_cache[:limit] if self._market_cache else []

    def fetch_price(self, token_id: str) -> Optional[float]:
        """CLOB API에서 토큰 가격 조회"""
        try:
            resp = requests.get(
                f"{self.clob_url}/price",
                params={"token_id": token_id, "side": "buy"},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            return float(data.get("price", 0))
        except Exception as e:
            print(f"[MarketData] fetch_price error: {e}")
            return None

    def fetch_prices_batch(self, token_ids: list) -> dict:
        """CLOB API에서 다중 토큰 가격 배치 조회"""
        try:
            resp = requests.get(
                f"{self.clob_url}/prices",
                params={"token_ids": ",".join(token_ids)},
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"[MarketData] fetch_prices_batch error: {e}")
            return {}

    def fetch_orderbook(self, token_id: str) -> Optional[dict]:
        """CLOB API에서 오더북 조회"""
        try:
            resp = requests.get(
                f"{self.clob_url}/book",
                params={"token_id": token_id},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"[MarketData] fetch_orderbook error: {e}")
            return None

    def get_market_snapshot(self, limit=30) -> list:
        """마켓 목록 + YES/NO 가격을 포함한 스냅샷 반환"""
        markets = self.fetch_active_markets(limit=limit)
        snapshot = []
        for m in markets:
            tokens = m.get("tokens", [])
            yes_token = None
            no_token = None
            for t in tokens:
                if t.get("outcome", "").upper() == "YES":
                    yes_token = t
                elif t.get("outcome", "").upper() == "NO":
                    no_token = t

            if not yes_token or not no_token:
                continue

            snapshot.append({
                "market_id": m.get("condition_id", m.get("id", "")),
                "title": m.get("question", m.get("title", "")),
                "yes_token_id": yes_token.get("token_id", ""),
                "no_token_id": no_token.get("token_id", ""),
                "yes_price": float(yes_token.get("price", 0)),
                "no_price": float(no_token.get("price", 0)),
                "volume_24h": float(m.get("volume24hr", 0)),
                "end_date": m.get("end_date_iso", m.get("endDate", "")),
            })
        return snapshot
```

**Step 4: 테스트 실행 → 통과 확인**

Run: `python tests/test_market_data.py`
Expected: "All tests passed!" (실제 API 호출이므로 인터넷 필요)

---

## Task 4: Type A 탐지기 (type_a_detector.py)

**Files:**
- Create: `src/type_a_detector.py`
- Create: `tests/test_type_a_detector.py`

**Step 1: 테스트 작성**

```python
# tests/test_type_a_detector.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.type_a_detector import TypeADetector

def test_detects_opportunity():
    detector = TypeADetector(threshold=0.98)
    markets = [
        {"market_id": "1", "title": "Test", "yes_price": 0.45, "no_price": 0.50,
         "volume_24h": 50000, "yes_token_id": "y1", "no_token_id": "n1", "end_date": ""},
    ]
    opps = detector.scan(markets)
    assert len(opps) == 1
    assert opps[0]["edge_pct"] > 0

def test_no_opportunity():
    detector = TypeADetector(threshold=0.98)
    markets = [
        {"market_id": "2", "title": "Test", "yes_price": 0.55, "no_price": 0.46,
         "volume_24h": 50000, "yes_token_id": "y2", "no_token_id": "n2", "end_date": ""},
    ]
    opps = detector.scan(markets)
    assert len(opps) == 0

def test_low_volume_excluded():
    detector = TypeADetector(threshold=0.98, min_volume=10000)
    markets = [
        {"market_id": "3", "title": "Test", "yes_price": 0.40, "no_price": 0.45,
         "volume_24h": 500, "yes_token_id": "y3", "no_token_id": "n3", "end_date": ""},
    ]
    opps = detector.scan(markets)
    assert len(opps) == 0

if __name__ == "__main__":
    test_detects_opportunity()
    test_no_opportunity()
    test_low_volume_excluded()
    print("All tests passed!")
```

**Step 2: 테스트 실행 → 실패 확인**

**Step 3: type_a_detector.py 구현**

```python
# src/type_a_detector.py

class TypeADetector:
    """Type A: YES + NO 합이 $1.00 미만인 무위험 차익 탐지"""

    def __init__(self, threshold=0.98, min_volume=10000):
        self.threshold = threshold
        self.min_volume = min_volume

    def scan(self, markets: list) -> list:
        opportunities = []
        for m in markets:
            yes_price = m.get("yes_price", 0)
            no_price = m.get("no_price", 0)
            volume = m.get("volume_24h", 0)

            if volume < self.min_volume:
                continue

            total = yes_price + no_price
            if total <= 0:
                continue

            if total < self.threshold:
                edge = 1.0 - total
                edge_pct = edge / total
                opportunities.append({
                    "market_id": m["market_id"],
                    "title": m.get("title", ""),
                    "type": "A",
                    "yes_price": yes_price,
                    "no_price": no_price,
                    "total": total,
                    "edge": edge,
                    "edge_pct": edge_pct,
                    "yes_token_id": m.get("yes_token_id", ""),
                    "no_token_id": m.get("no_token_id", ""),
                    "volume_24h": volume,
                    "confidence": 99,  # Type A는 수학적 확실성
                })
        return opportunities
```

**Step 4: 테스트 실행 → 통과 확인**

Run: `python tests/test_type_a_detector.py`
Expected: "All tests passed!"

---

## Task 5: Type C 분석기 (type_c_analyzer.py)

**Files:**
- Create: `config/prompts/scan_prompt.md`
- Create: `src/type_c_analyzer.py`
- Create: `tests/test_type_c_analyzer.py`

**Step 1: scan_prompt.md 작성**

```markdown
너는 예측시장 차익거래 전문 분석 AI다.
절대 원칙: "예측하지 마라. 비효율을 찾아라."

아래 Polymarket 시장 데이터를 분석하라.

## 분석 방법

각 마켓에 대해:
1. 베이스레이트 먼저: 유사 사건의 역사적 빈도 추정
2. 웹검색으로 최신 뉴스/여론/데이터 조사
3. 베이스레이트 + 정보 업데이트 = 추정 확률 (0~1)
4. |추정확률 - 시장가격| = edge
5. edge >= 5% AND 확신도 >= 75 일 때만 기회로 판단

## 출력 형식 (반드시 이 JSON만 출력, 다른 텍스트 없이)

```json
{"opportunities": [{"market_id": "string", "title": "string", "direction": "BUY_YES 또는 BUY_NO", "current_price": 0.00, "estimated_fair_value": 0.00, "edge_pct": 0.00, "confidence": 0-100, "reasoning": "근거 요약 (2-3문장)", "base_rate": "베이스레이트 근거", "time_sensitivity": "LOW | MEDIUM | HIGH"}]}
```

기회가 없으면: `{"opportunities": []}`
```

**Step 2: 테스트 작성 (Claude CLI mock)**

```python
# tests/test_type_c_analyzer.py
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.type_c_analyzer import TypeCAnalyzer

def test_parse_claude_response():
    analyzer = TypeCAnalyzer.__new__(TypeCAnalyzer)
    raw = json.dumps({
        "opportunities": [{
            "market_id": "abc",
            "market_title": "Test",
            "direction": "BUY_YES",
            "current_price": 0.40,
            "estimated_fair_value": 0.55,
            "edge_pct": 0.15,
            "confidence": 85,
            "reasoning": "Strong evidence",
            "time_sensitivity": "HIGH"
        }]
    })
    result = analyzer._parse_response(raw)
    assert len(result) == 1
    assert result[0]["confidence"] == 85

def test_filter_low_confidence():
    analyzer = TypeCAnalyzer.__new__(TypeCAnalyzer)
    analyzer.min_confidence = 70
    analyzer.min_edge_pct = 0.02
    opps = [
        {"confidence": 50, "edge_pct": 0.10},  # too low confidence
        {"confidence": 80, "edge_pct": 0.01},  # too low edge
        {"confidence": 85, "edge_pct": 0.05},  # good
    ]
    filtered = analyzer._filter_opportunities(opps)
    assert len(filtered) == 1
    assert filtered[0]["confidence"] == 85

def test_parse_invalid_response():
    analyzer = TypeCAnalyzer.__new__(TypeCAnalyzer)
    result = analyzer._parse_response("not json at all")
    assert result == []

if __name__ == "__main__":
    test_parse_claude_response()
    test_filter_low_confidence()
    test_parse_invalid_response()
    print("All tests passed!")
```

**Step 3: type_c_analyzer.py 구현**

```python
# src/type_c_analyzer.py
import subprocess
import json
from pathlib import Path


class TypeCAnalyzer:
    """Type C: Claude CLI로 정보 비대칭 차익 분석"""

    def __init__(self, prompt_path=None, min_confidence=75,
                 min_edge_pct=0.05, timeout=600, model="sonnet"):
        self.prompt_path = prompt_path
        self.min_confidence = min_confidence
        self.min_edge_pct = min_edge_pct
        self.timeout = timeout

    def analyze(self, market_snapshot: list) -> list:
        """시장 스냅샷을 Claude CLI로 분석"""
        if not market_snapshot:
            return []

        prompt_template = Path(self.prompt_path).read_text(encoding="utf-8")
        market_data_str = json.dumps(market_snapshot, indent=2, ensure_ascii=False)
        full_prompt = f"## 시장 데이터\n```json\n{market_data_str}\n```\n\n{prompt_template}"

        try:
            result = subprocess.run(
                ["claude", "-p", full_prompt, "--output-format", "json", "--max-turns", "5", "--model", self.model],
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            if result.returncode != 0:
                print(f"[TypeC] Claude CLI error: {result.stderr[:200]}")
                return []

            opportunities = self._parse_response(result.stdout)
            return self._filter_opportunities(opportunities)

        except subprocess.TimeoutExpired:
            print("[TypeC] Claude CLI timeout")
            return []
        except Exception as e:
            print(f"[TypeC] Error: {e}")
            return []

    def _parse_response(self, raw: str) -> list:
        """Claude 응답에서 opportunities 배열 추출"""
        try:
            # --output-format json은 {"result": "..."} 형태일 수 있음
            data = json.loads(raw)

            # 직접 opportunities가 있는 경우
            if "opportunities" in data:
                return data["opportunities"]

            # result 필드 안에 JSON이 있는 경우
            if "result" in data:
                inner = data["result"]
                if isinstance(inner, str):
                    inner_data = json.loads(inner)
                    return inner_data.get("opportunities", [])
                elif isinstance(inner, dict):
                    return inner.get("opportunities", [])

            return []
        except (json.JSONDecodeError, KeyError, TypeError):
            # JSON 파싱 실패 시 텍스트에서 JSON 블록 추출 시도
            try:
                start = raw.find("{")
                end = raw.rfind("}") + 1
                if start >= 0 and end > start:
                    data = json.loads(raw[start:end])
                    return data.get("opportunities", [])
            except (json.JSONDecodeError, KeyError):
                pass
            return []

    def _filter_opportunities(self, opportunities: list) -> list:
        """신뢰도 + 괴리 기준 필터링"""
        return [
            opp for opp in opportunities
            if opp.get("confidence", 0) >= self.min_confidence
            and opp.get("edge_pct", 0) >= self.min_edge_pct
        ]
```

**Step 4: 테스트 실행 → 통과 확인**

Run: `python tests/test_type_c_analyzer.py`
Expected: "All tests passed!"

---

## Task 6: 리스크 매니저 (risk_manager.py)

**Files:**
- Create: `src/risk_manager.py`
- Create: `tests/test_risk_manager.py`

**Step 1: 테스트 작성**

```python
# tests/test_risk_manager.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.risk_manager import RiskManager

def test_passes_normal():
    rm = RiskManager(balance=500)
    result = rm.check_trade(
        size_pct=0.05, type="A",
        daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
        open_positions_pct=0.10, is_halted=False, confidence=99
    )
    assert result["approved"] is True

def test_blocks_daily_limit():
    rm = RiskManager(balance=500)
    result = rm.check_trade(
        size_pct=0.05, type="C",
        daily_pnl_pct=-0.06, weekly_pnl_pct=-0.06,
        open_positions_pct=0.10, is_halted=False, confidence=80
    )
    assert result["approved"] is False
    assert "daily" in result["reason"].lower()

def test_blocks_position_limit():
    rm = RiskManager(balance=500)
    result = rm.check_trade(
        size_pct=0.05, type="C",
        daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
        open_positions_pct=0.28, is_halted=False, confidence=80
    )
    assert result["approved"] is False

def test_caps_size():
    rm = RiskManager(balance=500)
    result = rm.check_trade(
        size_pct=0.08, type="A",
        daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
        open_positions_pct=0.10, is_halted=False, confidence=99
    )
    assert result["approved"] is True
    assert result["adjusted_size_pct"] == 0.05

def test_type_c_high_confidence_allows_10pct():
    rm = RiskManager(balance=500)
    result = rm.check_trade(
        size_pct=0.10, type="C",
        daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
        open_positions_pct=0.10, is_halted=False, confidence=95
    )
    assert result["approved"] is True
    assert result["adjusted_size_pct"] == 0.10

if __name__ == "__main__":
    test_passes_normal()
    test_blocks_daily_limit()
    test_blocks_position_limit()
    test_caps_size()
    test_type_c_high_confidence_allows_10pct()
    print("All tests passed!")
```

**Step 2: 테스트 실행 → 실패 확인**

**Step 3: risk_manager.py 구현**

```python
# src/risk_manager.py

class RiskManager:
    def __init__(self, balance=500,
                 max_single_pct=0.05, max_single_type_c_pct=0.10,
                 max_open_pct=0.30, daily_limit=-0.05,
                 weekly_limit=-0.10):
        self.balance = balance
        self.max_single_pct = max_single_pct
        self.max_single_type_c_pct = max_single_type_c_pct
        self.max_open_pct = max_open_pct
        self.daily_limit = daily_limit
        self.weekly_limit = weekly_limit

    def check_trade(self, size_pct, type, daily_pnl_pct,
                    weekly_pnl_pct, open_positions_pct,
                    is_halted, confidence=0) -> dict:
        # Gate 0: Halt check
        if is_halted:
            return {"approved": False, "reason": "Bot is halted"}

        # Gate 1: Daily loss limit
        if daily_pnl_pct <= self.daily_limit:
            return {"approved": False, "reason": "Daily loss limit reached"}

        # Gate 2: Weekly loss limit
        if weekly_pnl_pct <= self.weekly_limit:
            return {"approved": False, "reason": "Weekly loss limit reached"}

        # Gate 3: Open positions limit
        if open_positions_pct + size_pct > self.max_open_pct:
            return {"approved": False, "reason": "Open positions limit exceeded"}

        # Gate 4: Size cap
        max_allowed = self.max_single_pct
        if type == "C" and confidence >= 90:
            max_allowed = self.max_single_type_c_pct

        adjusted_size_pct = min(size_pct, max_allowed)

        return {
            "approved": True,
            "reason": "All gates passed",
            "adjusted_size_pct": adjusted_size_pct,
            "adjusted_size_usdc": round(adjusted_size_pct * self.balance, 2),
        }

    def should_close_position(self, entry_price, current_price,
                              take_profit, stop_loss,
                              hours_to_resolution) -> dict:
        if current_price <= 0 or entry_price <= 0:
            return {"close": False}

        pnl_pct = (current_price - entry_price) / entry_price if entry_price else 0.0

        # Stop loss — use the actual stop_loss price level
        if current_price <= stop_loss:
            return {"close": True, "reason": "stop_loss", "pnl_pct": pnl_pct}

        # Take profit
        if take_profit and current_price >= take_profit:
            return {"close": True, "reason": "take_profit", "pnl_pct": pnl_pct}

        # Timeout: 1 hour before resolution
        if hours_to_resolution is not None and hours_to_resolution <= 1:
            return {"close": True, "reason": "timeout", "pnl_pct": pnl_pct}

        return {"close": False, "pnl_pct": pnl_pct}

    def should_halt(self, daily_pnl_pct, weekly_pnl_pct) -> dict:
        now = datetime.now(timezone.utc)
        if weekly_pnl_pct <= self.weekly_limit:
            halt_until = now + timedelta(hours=48)
            return {"halt": True, "reason": "Weekly loss limit breached",
                    "duration_hours": 48, "halt_until": halt_until.isoformat()}
        if daily_pnl_pct <= self.daily_limit:
            halt_until = now + timedelta(hours=24)
            return {"halt": True, "reason": "Daily loss limit breached",
                    "duration_hours": 24, "halt_until": halt_until.isoformat()}
        return {"halt": False, "reason": "Within limits",
                "duration_hours": 0, "halt_until": None}
```

**Step 4: 테스트 실행 → 통과 확인**

Run: `python tests/test_risk_manager.py`
Expected: "All tests passed!"

---

## Task 7: 디스코드 리포터 (discord_reporter.py)

**Files:**
- Create: `src/discord_reporter.py`
- Create: `tests/test_discord_reporter.py`

**Step 1: 테스트 작성 (웹훅 URL 없이 메시지 포맷 검증)**

```python
# tests/test_discord_reporter.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.discord_reporter import DiscordReporter

def test_format_trade_message():
    reporter = DiscordReporter(webhook_url="")
    msg = reporter.format_trade_message(
        action="BUY", market_title="Will Trump sign?", type="A",
        size_usdc=25.0, size_pct=0.05, entry_price=0.95,
        expected_profit=1.32, expected_profit_pct=0.053
    )
    assert "BUY" in msg
    assert "Trump" in msg
    assert "$25" in msg

def test_format_close_message():
    reporter = DiscordReporter(webhook_url="")
    msg = reporter.format_close_message(
        market_title="Fed rates?", reason="stop_loss",
        pnl=-7.50, pnl_pct=-0.03, daily_pnl=-12.30, daily_pnl_pct=-0.025
    )
    assert "stop_loss" in msg.lower() or "손절" in msg

def test_format_hourly_report():
    reporter = DiscordReporter(webhook_url="")
    msg = reporter.format_hourly_report(
        daily_pnl=8.50, daily_pnl_pct=0.017,
        open_positions=2, open_value=45.0,
        trades_today=5, wins=3, losses=2
    )
    assert "8.50" in msg or "8.5" in msg

if __name__ == "__main__":
    test_format_trade_message()
    test_format_close_message()
    test_format_hourly_report()
    print("All tests passed!")
```

**Step 2: 테스트 실행 → 실패 확인**

**Step 3: discord_reporter.py 구현**

```python
# src/discord_reporter.py
import requests
from datetime import datetime, timezone


class DiscordReporter:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def send(self, content: str):
        if not self.webhook_url:
            print(f"[Discord] (no webhook) {content[:100]}")
            return
        try:
            requests.post(self.webhook_url, json={"content": content}, timeout=10)
        except Exception as e:
            print(f"[Discord] Send error: {e}")

    def format_trade_message(self, action, market_title, type, size_usdc,
                             size_pct, entry_price, expected_profit=0,
                             expected_profit_pct=0) -> str:
        type_label = "무위험 차익" if type == "A" else "정보 비대칭"
        return (
            f"🟢 **{action} 체결**\n"
            f"마켓: {market_title}\n"
            f"타입: Type {type} ({type_label})\n"
            f"사이즈: ${size_usdc:.2f} ({size_pct:.1%})\n"
            f"진입가: ${entry_price:.4f}\n"
            f"예상 수익: ${expected_profit:.2f} ({expected_profit_pct:.1%})"
        )

    def format_close_message(self, market_title, reason, pnl, pnl_pct,
                             daily_pnl, daily_pnl_pct) -> str:
        emoji = "🟢" if pnl >= 0 else "🔴"
        reason_kr = {"stop_loss": "손절", "take_profit": "익절",
                     "timeout": "타임아웃"}.get(reason, reason)
        return (
            f"{emoji} **{reason_kr} 청산**\n"
            f"마켓: {market_title}\n"
            f"손익: ${pnl:+.2f} ({pnl_pct:+.1%})\n"
            f"일일 PnL: ${daily_pnl:+.2f} ({daily_pnl_pct:+.1%})"
        )

    def format_hourly_report(self, daily_pnl, daily_pnl_pct,
                             open_positions, open_value,
                             trades_today, wins, losses) -> str:
        now = datetime.now(timezone.utc).strftime("%H:%M")
        return (
            f"📊 **상태 리포트 ({now} UTC)**\n"
            f"일일 PnL: ${daily_pnl:+.2f} ({daily_pnl_pct:+.1%})\n"
            f"오픈 포지션: {open_positions}건 (${open_value:.2f})\n"
            f"오늘 거래: {trades_today}건 (승 {wins} / 패 {losses})"
        )

    def format_daily_report(self, date, total_pnl, total_pnl_pct,
                            total_trades, win_rate, best_trade,
                            worst_trade, cumulative_pnl, cumulative_pnl_pct,
                            balance) -> str:
        return (
            f"📈 **일일 마감 ({date})**\n"
            f"총 PnL: ${total_pnl:+.2f} ({total_pnl_pct:+.1%})\n"
            f"총 거래: {total_trades}건 (승률 {win_rate:.0%})\n"
            f"최대 수익: ${best_trade:+.2f}\n"
            f"최대 손실: ${worst_trade:+.2f}\n"
            f"누적 PnL: ${cumulative_pnl:+.2f} ({cumulative_pnl_pct:+.1%})\n"
            f"잔고: ${balance:.2f}"
        )

    def format_alert(self, reason, daily_pnl, daily_pnl_pct, action, resume) -> str:
        return (
            f"🚨 **긴급: {reason}**\n"
            f"일일 PnL: ${daily_pnl:+.2f} ({daily_pnl_pct:+.1%})\n"
            f"조치: {action}\n"
            f"재개: {resume}"
        )

    def notify_trade(self, **kwargs):
        self.send(self.format_trade_message(**kwargs))

    def notify_close(self, **kwargs):
        self.send(self.format_close_message(**kwargs))

    def notify_hourly(self, **kwargs):
        self.send(self.format_hourly_report(**kwargs))

    def notify_daily(self, **kwargs):
        self.send(self.format_daily_report(**kwargs))

    def notify_alert(self, **kwargs):
        self.send(self.format_alert(**kwargs))
```

**Step 4: 테스트 실행 → 통과 확인**

Run: `python tests/test_discord_reporter.py`
Expected: "All tests passed!"

---

## Task 8: 주문 실행기 (trader.py)

**Files:**
- Create: `src/trader.py`

**Step 1: trader.py 구현**

```python
# src/trader.py
from py_clob_client.client import ClobClient


class Trader:
    """Polymarket CLOB API로 주문 실행"""

    def __init__(self, private_key: str, wallet_address: str,
                 dry_run=True, chain_id=137):
        self.dry_run = dry_run
        self.wallet_address = wallet_address

        if not dry_run and private_key:
            self.client = ClobClient(
                "https://clob.polymarket.com",
                key=private_key,
                chain_id=chain_id,
                signature_type=0,
                funder=wallet_address,
            )
            self.client.set_api_creds(self.client.create_or_derive_api_creds())
        else:
            self.client = None

    def buy(self, token_id: str, amount: float, price: float) -> dict:
        """지정가 매수 주문"""
        if self.dry_run:
            return {
                "order_id": f"dry_run_{token_id[:8]}",
                "status": "dry_run",
                "token_id": token_id,
                "amount": amount,
                "price": price,
            }

        try:
            order = self.client.create_and_post_order({
                "token_id": token_id,
                "price": price,
                "size": amount,
                "side": "BUY",
            })
            return {
                "order_id": order.get("orderID", ""),
                "status": order.get("status", "unknown"),
                "token_id": token_id,
                "amount": amount,
                "price": price,
            }
        except Exception as e:
            return {"order_id": "", "status": "error", "error": str(e)}

    def sell(self, token_id: str, amount: float, price: float) -> dict:
        """지정가 매도 주문"""
        if self.dry_run:
            return {
                "order_id": f"dry_run_sell_{token_id[:8]}",
                "status": "dry_run",
                "token_id": token_id,
                "amount": amount,
                "price": price,
            }

        try:
            order = self.client.create_and_post_order({
                "token_id": token_id,
                "price": price,
                "size": amount,
                "side": "SELL",
            })
            return {
                "order_id": order.get("orderID", ""),
                "status": order.get("status", "unknown"),
                "token_id": token_id,
                "amount": amount,
                "price": price,
            }
        except Exception as e:
            return {"order_id": "", "status": "error", "error": str(e)}

    def cancel_order(self, order_id: str) -> bool:
        if self.dry_run:
            return True
        try:
            self.client.cancel(order_id)
            return True
        except Exception:
            return False

    def execute_type_a(self, yes_token_id, no_token_id,
                       yes_price, no_price, size_usdc) -> dict:
        """Type A: YES + NO 양쪽 매수"""
        total_cost = yes_price + no_price
        if total_cost >= 1.0:
            return {"status": "skip", "reason": "no edge"}

        # 각 사이드에 할당할 금액
        yes_amount = size_usdc / 2
        no_amount = size_usdc / 2

        yes_result = self.buy(yes_token_id, yes_amount, yes_price)
        no_result = self.buy(no_token_id, no_amount, no_price)

        return {
            "status": "executed",
            "yes_order": yes_result,
            "no_order": no_result,
            "total_cost": total_cost * (size_usdc / 2),
            "expected_return": size_usdc / 2,  # $1.00 per pair
        }

    def execute_type_c(self, token_id, direction, price, size_usdc) -> dict:
        """Type C: 단방향 매수"""
        if direction == "BUY_YES" or direction == "BUY_NO":
            return self.buy(token_id, size_usdc, price)
        return {"status": "error", "reason": f"Unknown direction: {direction}"}
```

이 모듈은 실제 API 호출이 필요하므로 dry_run 모드로 검증. 실 API 테스트는 Phase 3에서 소액으로 진행.

---

## Task 9: 메인 스캐너 (scanner.py)

**Files:**
- Create: `src/scanner.py`

**Step 1: scanner.py 구현 (전체 30분 사이클)**

```python
#!/usr/bin/env python3
# src/scanner.py
"""
Polymarket Arbitrage Bot - Main Scanner
launchd가 30분마다 실행하는 엔트리포인트.
실제 구현에서는 fcntl lock 파일, RotatingFileHandler, 지갑 잔고 동기화 등이 추가됨.
"""
import sys
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    POLYGON_PRIVATE_KEY, POLYMARKET_WALLET_ADDRESS, DRY_RUN,
    INITIAL_BALANCE, DB_PATH, LOG_DIR, PROMPTS_DIR,
    DISCORD_WEBHOOK_URL, TYPE_A_THRESHOLD,
    TYPE_C_MIN_CONFIDENCE, TYPE_C_MIN_EDGE_PCT, TYPE_C_MIN_VOLUME_24H,
    TAKE_PROFIT_CONVERGENCE, CLAUDE_CLI_TIMEOUT,
    MAX_SINGLE_TRADE_PCT, MAX_SINGLE_TRADE_TYPE_C_PCT,
    MAX_OPEN_POSITIONS_PCT, STOP_LOSS_PCT,
    DAILY_LOSS_LIMIT_PCT, WEEKLY_LOSS_LIMIT_PCT,
)
from src.market_data import MarketDataCollector
from src.type_a_detector import TypeADetector
from src.type_c_analyzer import TypeCAnalyzer
from src.risk_manager import RiskManager
from src.trader import Trader
from src.position_store import PositionStore
from src.discord_reporter import DiscordReporter

# Logging
LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "scanner.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("scanner")


def run_scan():
    log.info("=== Scan cycle start ===")

    # Initialize components
    store = PositionStore(str(DB_PATH))
    state = store.get_bot_state()
    reporter = DiscordReporter(DISCORD_WEBHOOK_URL)

    # Initialize balance on first run
    if state["balance"] == 0:
        store.update_bot_state(balance=INITIAL_BALANCE)
        state = store.get_bot_state()

    balance = state["balance"]
    risk = RiskManager(
        balance=balance,
        max_single_pct=MAX_SINGLE_TRADE_PCT,
        max_single_type_c_pct=MAX_SINGLE_TRADE_TYPE_C_PCT,
        max_open_pct=MAX_OPEN_POSITIONS_PCT,
        daily_limit=DAILY_LOSS_LIMIT_PCT,
        weekly_limit=WEEKLY_LOSS_LIMIT_PCT,
    )

    # Step 1: Halt check
    if state["is_halted"]:
        halt_until = state.get("halt_until", "")
        if halt_until:
            halt_dt = datetime.fromisoformat(halt_until)
            if datetime.now(timezone.utc) < halt_dt:
                log.info(f"Bot halted until {halt_until}. Skipping.")
                return
            else:
                store.update_bot_state(is_halted=0, halt_reason=None, halt_until=None)
                log.info("Halt period expired. Resuming.")
        else:
            log.info("Bot halted (no expiry). Skipping.")
            return

    daily_pnl_pct = state["daily_pnl"] / balance if balance > 0 else 0
    weekly_pnl_pct = state["weekly_pnl"] / balance if balance > 0 else 0

    # Check halt conditions
    halt_check = risk.should_halt(daily_pnl_pct, weekly_pnl_pct)
    if halt_check["halt"]:
        halt_until = (datetime.now(timezone.utc) + timedelta(hours=halt_check["hours"])).isoformat()
        store.update_bot_state(is_halted=1, halt_reason=halt_check["reason"], halt_until=halt_until)
        reporter.notify_alert(
            reason=f"{halt_check['reason']} 도달",
            daily_pnl=state["daily_pnl"], daily_pnl_pct=daily_pnl_pct,
            action=f"{halt_check['hours']}시간 거래 중단",
            resume=halt_until,
        )
        log.warning(f"HALT: {halt_check['reason']}")
        return

    # Step 2: Market data
    collector = MarketDataCollector()
    snapshot = collector.get_market_snapshot(limit=30)
    log.info(f"Fetched {len(snapshot)} markets")

    if not snapshot:
        store.update_bot_state(last_scan_at=datetime.now(timezone.utc).isoformat())
        return

    # Step 3: Type A scan
    type_a = TypeADetector(threshold=TYPE_A_THRESHOLD, min_volume=TYPE_C_MIN_VOLUME_24H)
    type_a_opps = type_a.scan(snapshot)

    for opp in type_a_opps:
        log.info(f"Type A opportunity: {opp['title']} edge={opp['edge_pct']:.2%}")
        trade_check = risk.check_trade(
            size_pct=MAX_SINGLE_TRADE_PCT, type="A",
            daily_pnl_pct=daily_pnl_pct, weekly_pnl_pct=weekly_pnl_pct,
            open_positions_pct=store.get_total_open_position_pct(),
            is_halted=False, confidence=99,
        )
        if trade_check["approved"]:
            size = trade_check["adjusted_size_usdc"]
            trader = Trader(POLYGON_PRIVATE_KEY, POLYMARKET_WALLET_ADDRESS, dry_run=DRY_RUN)
            result = trader.execute_type_a(
                opp["yes_token_id"], opp["no_token_id"],
                opp["yes_price"], opp["no_price"], size,
            )
            pos_id = store.open_position(
                market_id=opp["market_id"], type="A", direction="BOTH",
                entry_price=opp["total"], size_usdc=size,
                size_pct=trade_check["adjusted_size_pct"],
                take_profit=1.0, stop_loss=opp["total"] * (1 + STOP_LOSS_PCT),
                reasoning=f"Type A arb: {opp['total']:.4f}",
            )
            reporter.notify_trade(
                action="BUY", market_title=opp["title"], type="A",
                size_usdc=size, size_pct=trade_check["adjusted_size_pct"],
                entry_price=opp["total"], expected_profit=opp["edge"] * size,
                expected_profit_pct=opp["edge_pct"],
            )
            log.info(f"Type A trade executed: pos_id={pos_id}")

    # Step 4: Type C scan (Claude CLI)
    prompt_path = str(PROMPTS_DIR / "scan_prompt.md")
    type_c = TypeCAnalyzer(
        prompt_path=prompt_path,
        min_confidence=TYPE_C_MIN_CONFIDENCE,
        min_edge_pct=TYPE_C_MIN_EDGE_PCT,
        timeout=CLAUDE_CLI_TIMEOUT,
    )

    # Only analyze high-volume markets
    high_volume = [m for m in snapshot if m.get("volume_24h", 0) >= TYPE_C_MIN_VOLUME_24H]
    type_c_opps = type_c.analyze(high_volume)

    for opp in type_c_opps:
        log.info(f"Type C opportunity: {opp.get('market_title', '')} confidence={opp.get('confidence', 0)}")
        trade_check = risk.check_trade(
            size_pct=MAX_SINGLE_TRADE_PCT, type="C",
            daily_pnl_pct=daily_pnl_pct, weekly_pnl_pct=weekly_pnl_pct,
            open_positions_pct=store.get_total_open_position_pct(),
            is_halted=False, confidence=opp.get("confidence", 0),
        )
        if trade_check["approved"]:
            size = trade_check["adjusted_size_usdc"]
            direction = opp.get("direction", "BUY_YES")
            current_price = opp.get("current_price", 0)
            fair_value = opp.get("estimated_fair_value", 0)

            # Determine token
            market_match = next((m for m in snapshot if m["market_id"] == opp.get("market_id")), None)
            if not market_match:
                continue

            token_id = market_match["yes_token_id"] if direction == "BUY_YES" else market_match["no_token_id"]

            trader = Trader(POLYGON_PRIVATE_KEY, POLYMARKET_WALLET_ADDRESS, dry_run=DRY_RUN)
            result = trader.execute_type_c(token_id, direction, current_price, size)

            edge = abs(fair_value - current_price)
            take_profit = current_price + (edge * TAKE_PROFIT_CONVERGENCE)

            pos_id = store.open_position(
                market_id=opp.get("market_id", ""),
                type="C", direction=direction,
                entry_price=current_price, size_usdc=size,
                size_pct=trade_check["adjusted_size_pct"],
                take_profit=take_profit,
                stop_loss=current_price * (1 + STOP_LOSS_PCT),
                reasoning=opp.get("reasoning", ""),
            )
            reporter.notify_trade(
                action="BUY", market_title=opp.get("market_title", ""),
                type="C", size_usdc=size, size_pct=trade_check["adjusted_size_pct"],
                entry_price=current_price, expected_profit=edge * size,
                expected_profit_pct=opp.get("edge_pct", 0),
            )
            log.info(f"Type C trade executed: pos_id={pos_id}")

    # Step 7: Position monitoring
    open_positions = store.get_open_positions()
    for pos in open_positions:
        market_match = next((m for m in snapshot if m["market_id"] == pos["market_id"]), None)
        if not market_match:
            continue

        if pos["direction"] == "BOTH":
            current_price = market_match["yes_price"] + market_match["no_price"]
        elif pos["direction"] == "BUY_YES":
            current_price = market_match["yes_price"]
        else:
            current_price = market_match["no_price"]

        store.update_position_price(pos["id"], current_price)

        # Calculate hours to resolution
        hours_to_res = None
        end_date = market_match.get("end_date", "")
        if end_date:
            try:
                end_dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                hours_to_res = (end_dt - datetime.now(timezone.utc)).total_seconds() / 3600
            except (ValueError, TypeError):
                pass

        close_check = risk.should_close_position(
            entry_price=pos["entry_price"], current_price=current_price,
            take_profit=pos["take_profit"], stop_loss=pos["stop_loss"],
            hours_to_resolution=hours_to_res,
        )

        if close_check.get("close"):
            pnl = (current_price - pos["entry_price"]) * pos["size_usdc"]
            status = "closed_profit" if pnl >= 0 else "closed_loss"
            store.close_position(pos["id"], status=status, pnl=pnl)

            # Update daily PnL
            new_daily = state["daily_pnl"] + pnl
            new_weekly = state["weekly_pnl"] + pnl
            new_balance = balance + pnl
            store.update_bot_state(daily_pnl=new_daily, weekly_pnl=new_weekly, balance=new_balance)

            reporter.notify_close(
                market_title=market_match.get("title", ""),
                reason=close_check["reason"], pnl=pnl,
                pnl_pct=close_check.get("pnl_pct", 0),
                daily_pnl=new_daily,
                daily_pnl_pct=new_daily / balance if balance > 0 else 0,
            )
            log.info(f"Position closed: {pos['id']} reason={close_check['reason']} pnl=${pnl:.2f}")

    # Update last scan time
    store.update_bot_state(last_scan_at=datetime.now(timezone.utc).isoformat())

    # Hourly report (at the top of each hour, roughly)
    now = datetime.now(timezone.utc)
    if now.minute == 0 or (now.minute == 1 and now.second < 30):
        open_pos = store.get_open_positions()
        open_value = sum(p["size_usdc"] for p in open_pos)
        reporter.notify_hourly(
            daily_pnl=state["daily_pnl"], daily_pnl_pct=daily_pnl_pct,
            open_positions=len(open_pos), open_value=open_value,
            trades_today=0, wins=0, losses=0,
        )

    log.info("=== Scan cycle end ===")


def init_db():
    """DB 초기화 + API 연결 테스트"""
    store = PositionStore(str(DB_PATH))
    store.update_bot_state(balance=INITIAL_BALANCE)
    log.info(f"DB initialized at {DB_PATH}")
    log.info(f"Initial balance: ${INITIAL_BALANCE}")

    collector = MarketDataCollector()
    markets = collector.fetch_active_markets(limit=3)
    log.info(f"API test: fetched {len(markets)} markets")
    if markets:
        log.info(f"First market: {markets[0].get('question', 'N/A')}")
    log.info("Init complete!")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "--init":
            init_db()
        elif sys.argv[1] == "--dry-run":
            run_scan()
        else:
            print(f"Usage: {sys.argv[0]} [--init|--dry-run]")
    else:
        run_scan()
```

---

## Task 10: launchd 설정 + setup.sh

**Files:**
- Create: `launchd/com.polybot.scanner.plist`
- Create: `setup.sh`

**Step 1: plist 작성**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.polybot.scanner</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>REPLACE_WITH_ABSOLUTE_PATH/src/scanner.py</string>
    </array>
    <key>StartInterval</key>
    <integer>1800</integer>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
    <key>WorkingDirectory</key>
    <string>REPLACE_WITH_ABSOLUTE_PATH</string>
    <key>StandardOutPath</key>
    <string>REPLACE_WITH_ABSOLUTE_PATH/logs/scanner.log</string>
    <key>StandardErrorPath</key>
    <string>REPLACE_WITH_ABSOLUTE_PATH/logs/scanner_error.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>POLYBOT_HOME</key>
        <string>REPLACE_WITH_ABSOLUTE_PATH</string>
    </dict>
</dict>
</plist>
```

**Step 2: setup.sh 작성**

```bash
#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PLIST_SRC="$SCRIPT_DIR/launchd/com.polybot.scanner.plist"
PLIST_DST="$HOME/Library/LaunchAgents/com.polybot.scanner.plist"

echo "=== Polymarket Bot Setup ==="
echo "Project dir: $SCRIPT_DIR"

# 1. Install dependencies
echo "[1/5] Installing Python dependencies..."
pip3 install -r "$SCRIPT_DIR/requirements.txt"

# 2. Create directories
echo "[2/5] Creating directories..."
mkdir -p "$SCRIPT_DIR/data" "$SCRIPT_DIR/logs"

# 3. Check .env
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    cp "$SCRIPT_DIR/.env.example" "$SCRIPT_DIR/.env"
    echo "[3/5] Created .env from .env.example - EDIT THIS FILE!"
    echo "  → $SCRIPT_DIR/.env"
else
    echo "[3/5] .env already exists"
fi

# 4. Configure launchd plist
echo "[4/5] Configuring launchd..."
sed "s|REPLACE_WITH_ABSOLUTE_PATH|$SCRIPT_DIR|g" "$PLIST_SRC" > "$PLIST_DST"
echo "  → Installed to $PLIST_DST"

# 5. Init DB
echo "[5/5] Initializing database..."
python3 "$SCRIPT_DIR/src/scanner.py" --init

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "  1. Edit .env with your keys: nano $SCRIPT_DIR/.env"
echo "  2. Test dry-run: python3 $SCRIPT_DIR/src/scanner.py --dry-run"
echo "  3. Start bot: launchctl load $PLIST_DST"
echo "  4. Stop bot:  launchctl unload $PLIST_DST"
echo "  5. View logs:  tail -f $SCRIPT_DIR/logs/scanner.log"
```

---

## Task 순서 요약

| Task | 내용 | 의존성 | 예상 시간 |
|------|------|--------|----------|
| 1 | 스캐폴딩 + 설정 | 없음 | 5분 |
| 2 | SQLite 데이터 레이어 | Task 1 | 10분 |
| 3 | 시장 데이터 수집 | Task 1 | 10분 |
| 4 | Type A 탐지기 | Task 1 | 5분 |
| 5 | Type C 분석기 (Claude CLI) | Task 1 | 10분 |
| 6 | 리스크 매니저 | Task 1 | 10분 |
| 7 | 디스코드 리포터 | Task 1 | 5분 |
| 8 | 주문 실행기 | Task 1 | 5분 |
| 9 | 메인 스캐너 | Task 2~8 전부 | 15분 |
| 10 | launchd + setup | Task 9 | 5분 |

**총 예상: ~80분**

Task 2~8은 서로 독립적이므로 병렬 구현 가능. Task 9는 모든 모듈 완성 후 통합.
