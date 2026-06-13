# Design: Polymarket Copy Trading Bot (002-6-4)

> Date: 2026-03-21
> Status: Approved
> Architecture: Pipeline (002-6-1 pattern)

---

## 1. Overview

### Purpose
Polymarket에서 수익성 높은 트레이더의 지갑을 자동으로 발견하고, 실시간 WebSocket으로 거래를 감지하여, CLOB API로 복제 주문을 실행하는 End-to-End 자동화 봇.

### Key Decisions
- **독립 프로젝트** (002-6-4): 002-6-1 아비트리지 봇과 분리
- **직접 구현**: py-clob-client로 주문 실행 (외부 봇 의존 없음, 수수료 0%)
- **DRY_RUN 우선**: 모의 실행으로 검증 후 실전 전환
- **Discord Webhook**: 기존 002-6-1과 동일한 알림 채널

### Budget
- MVP: $75 (테스트)
- Scale: 검증 후 추가 투입 계획

---

## 2. Architecture

### Pipeline Architecture

```
[Wallet Scanner] → [Wallet Scorer] → wallets.json
     (매 6시간)       (스캔 직후)         ↓
                                   [Trade Monitor]
                                   (WebSocket 실시간)
                                        ↓
                                   [Risk Manager]
                                   (매 주문 전)
                                        ↓
                                   [Copy Executor]
                                   (CLOB API)
                                        ↓
                                   [Position Store + Discord]
```

### Module Map

```
002-6-4_Copy_Trading/
├── .env
├── requirements.txt
├── config/
│   ├── settings.py
│   └── wallets.json
├── src/
│   ├── wallet_scanner.py      # 지갑 발견 (Data API 리더보드)
│   ├── wallet_scorer.py       # 10대 지표 스코어링
│   ├── trade_monitor.py       # WebSocket 실시간 감지 (메인 엔트리)
│   ├── copy_executor.py       # CLOB API 복제 주문
│   ├── risk_manager.py        # 손절/한도/포지션 관리
│   ├── position_store.py      # SQLite DB
│   ├── discord_reporter.py    # 알림
│   └── dashboard.py           # Flask 대시보드
├── data/
│   └── bot.db
├── logs/
├── docs/plans/
└── tests/
```

### Entry Points

| 명령 | 역할 | 실행 방식 |
|------|------|-----------|
| `python src/trade_monitor.py` | 메인: WebSocket 감지 + 복제 실행 | 상시 데몬 |
| `python src/wallet_scanner.py` | 보조: 지갑 발굴/스코어링 | 주기적 (매 6시간) |
| `python src/dashboard.py` | 대시보드 | 웹 서버 |

---

## 3. Data Flow

### 지갑 발견 플로우

```
Data API 리더보드 (4조합 × 50개)
    ↓ 중복 제거
후보 100~150개
    ↓ Wallet Scorer (10대 지표)
    ↓ 점수 70+ 필터링
추적 대상 6~10개
    ↓ wallets.json 업데이트
Trade Monitor에 전달
```

### 복제 실행 플로우

```
WebSocket msg (last_trade_price)
    ↓ TX hash 추출
    ↓ Data API로 거래 상세 조회
    ↓ maker/taker가 추적 지갑?
        NO → skip
        YES ↓
    Risk Manager 게이트 체크
        BLOCK → log + skip
        APPROVE ↓
    Slippage 체크 (5% 이내?)
        FAIL → skip
        PASS ↓
    Copy Executor: CLOB API 주문
        ↓ 99¢ limit sell 설정
    Position Store 저장
    Discord 알림 발송
```

---

## 4. Module Specifications

### 4.1 wallet_scanner.py

**책임**: Data API에서 리더보드 데이터를 수집하여 후보 지갑을 발굴.

**주요 함수**:
- `fetch_leaderboard(period, sort, limit)` → 리더보드 조회
- `scan()` → 4가지 조합으로 후보 수집 + 중복 제거
- `run_scan_loop()` → 매 6시간 반복 실행

**API 호출**:
- `GET data-api.polymarket.com/v1/leaderboard`
  - params: `period=month|week`, `sort=pnl|volume`, `limit=50`

### 4.2 wallet_scorer.py

**책임**: 후보 지갑에 대해 10대 지표를 계산하고 종합 점수를 매긴다.

**10대 지표 (가중치)**:
| # | 지표 | 최소값 | 가중치 |
|---|------|--------|--------|
| 1 | Win Rate | 60% | 15% |
| 2 | Sharpe Ratio | 1.0 | 20% |
| 3 | Hold Time | 4h | 10% |
| 4 | Account Age | 120일 | 5% |
| 5 | Monthly Trade Count | 10~100 | 5% |
| 6 | ROI per Trade | 2% | 15% |
| 7 | Gain/Loss Ratio | 2.0 | 15% |
| 8 | Category Focus | 2~3개 | 5% |
| 9 | Liquidity Market % | 80% | 5% |
| 10 | Recent Activity | 30일 내 | 5% |

**주요 함수**:
- `score(wallet_address)` → WalletScore dataclass
- `score_all(candidates)` → 전체 후보 스코어링
- `passes_minimum(score)` → 10대 기준 통과 여부

**API 호출**:
- `GET data-api.polymarket.com/v1/positions?user=0x...`
- `GET data-api.polymarket.com/v1/trades?user=0x...`

### 4.3 trade_monitor.py (메인 엔트리)

**책임**: WebSocket으로 Polymarket 전체 거래를 실시간 수신하고, 추적 지갑의 거래를 감지.

**핵심 로직**:
1. WebSocket 연결 (`wss://ws-subscriptions-clob.polymarket.com/ws/market`)
2. `last_trade_price` 이벤트 수신
3. 이벤트에서 TX hash 추출
4. Data API로 거래 상세 조회 → maker/taker 식별
5. 추적 지갑 매칭 시 → Copy Executor 호출

**대안 접근 (TX hash 없을 경우)**:
- Data API polling: 추적 지갑별 최근 거래를 10초 간격으로 조회
- `GET data-api.polymarket.com/v1/trades?user=0x...&limit=5`
- WebSocket보다 느리지만 (10초 vs 2초), 더 안정적이고 구현 간단

**결정**: WebSocket 우선 시도, 실패 시 Data API polling으로 폴백

### 4.4 copy_executor.py

**책임**: 감지된 거래 신호를 받아 CLOB API로 복제 주문을 실행.

**주요 함수**:
- `execute_copy(signal)` → 복제 주문 실행
- `calc_copy_size(signal, allocation)` → 복제 사이즈 계산
- `set_exit_order(token_id, price)` → 99¢ 자동 매도 설정

**실행 흐름**:
1. Risk Manager 승인 확인
2. 현재 가격 대비 슬리피지 체크 (5% 이내)
3. 3-5-1 배분에 따른 사이즈 계산
4. CLOB API 주문 (DRY_RUN: mock / LIVE: 실제)
5. 99¢ limit sell 설정
6. Position Store 저장 + Discord 알림

### 4.5 risk_manager.py

**책임**: 모든 주문 전 리스크 게이트를 체크하여 승인/거부.

**게이트 (순서대로)**:
1. Circuit breaker halt 체크
2. 일일 손실 한도 (-13%) 체크
3. 주간 손실 한도 (-20%) 체크
4. 동시 포지션 수 (최대 5개) 체크
5. 단일 거래 사이즈 (자본의 8%) 체크
6. 가격 범위 (5¢~90¢) 체크
7. 슬리피지 (5% 이내) 체크

### 4.6 position_store.py

**책임**: SQLite로 모든 상태를 영속적으로 저장.

**테이블**:
- `tracked_wallets` — 추적 대상 지갑 + 점수 + 메타데이터
- `copy_trades` — 복제 거래 기록 (포지션, P&L, 상태)
- `bot_state` — 봇 실행 상태 (일일 P&L, 주간 P&L, halt 상태)

### 4.7 discord_reporter.py

**책임**: Discord Webhook으로 이벤트 알림 발송.

**알림 유형**:
- 복제 거래 실행 (BUY)
- 포지션 청산 (SELL / 정산)
- 일일/주간 P&L 요약
- 리스크 경고 (손실 한도 접근)
- 새 지갑 추가/제거

### 4.8 dashboard.py

**책임**: Flask 웹 대시보드로 실시간 모니터링.

**페이지**:
- 포트폴리오 현황 (총 P&L, 포지션, 배분)
- 추적 지갑 목록 (점수, 성과, 상태)
- 거래 히스토리 (복제 기록, 승률)
- 리스크 현황 (일일/주간 한도)

---

## 5. Database Schema

```sql
CREATE TABLE tracked_wallets (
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

CREATE TABLE copy_trades (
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

CREATE TABLE bot_state (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TEXT
);
```

---

## 6. Configuration

### settings.py

```python
# Execution
DRY_RUN = True
INITIAL_BALANCE = 75.0

# WebSocket
WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
WS_PING_INTERVAL = 10

# Wallet Scan
SCAN_INTERVAL = 21600           # 6 hours
LEADERBOARD_LIMIT = 50
MIN_WALLET_SCORE = 70

# Scoring Thresholds
MIN_WIN_RATE = 0.60
MIN_SHARPE_RATIO = 1.0
MIN_HOLD_TIME_HOURS = 4.0
MIN_ACCOUNT_AGE_DAYS = 120
MAX_MONTHLY_TRADES = 100
MIN_MONTHLY_TRADES = 10
MIN_ROI_PER_TRADE = 0.02
MIN_GAIN_LOSS_RATIO = 2.0

# Copy Execution
COPY_MAX_SINGLE_TRADE_PCT = 0.08
COPY_MAX_OPEN_POSITIONS = 5
COPY_SLIPPAGE_LIMIT = 0.05
COPY_PRICE_RANGE_MIN = 0.05
COPY_PRICE_RANGE_MAX = 0.90
FILL_PREMIUM = 0.02
AUTO_EXIT_PRICE = 0.99

# Risk Management
DAILY_LOSS_LIMIT_PCT = -0.13
WEEKLY_LOSS_LIMIT_PCT = -0.20
WEEKLY_HALT_HOURS = 24

# Take Profit / Stop Loss
TAKE_PROFIT_PCT = 0.30
STOP_LOSS_PCT = -0.20

# 3-5-1 Portfolio
GRINDER_PCT = 0.50
SPECIALIST_PCT = 0.30
WHALE_PCT = 0.20
```

### .env

```
POLYGON_PRIVATE_KEY=
POLYMARKET_WALLET_ADDRESS=
DISCORD_WEBHOOK_URL=
DRY_RUN=true
INITIAL_BALANCE=75
```

---

## 7. Error Handling

| 시나리오 | 대응 |
|---------|------|
| WebSocket 연결 끊김 | 자동 재연결 (exponential backoff, max 5회) |
| CLOB API 주문 실패 | 1회 재시도 → 실패 시 skip + Discord 경고 |
| Data API 타임아웃 | 5초 타임아웃, 3회 재시도 |
| 슬리피지 초과 | 주문 취소 + 로그 |
| 일일 손실 한도 도달 | 24시간 halt + Discord 경고 |
| 주간 손실 한도 도달 | 24시간 halt + Discord 경고 |
| 지갑 비활성 30일+ | 자동 제거 + 스캐너가 대체 지갑 탐색 |

---

## 8. Testing Strategy

1. **Unit Tests**: 각 모듈의 핵심 함수 (scorer, risk_manager, executor)
2. **DRY_RUN 통합 테스트**: 전체 파이프라인 모의 실행
3. **Paper Trading**: 2주간 실제 시장 데이터로 모의 거래 기록
4. **Live 전환**: Paper Trading 성공 후 소액($10~20)으로 실전 테스트

---

## 9. Success Criteria

### MVP (2주 Paper Trading)
- 일평균 3+ 복제 거래 실행
- Win Rate 55%+
- 최대 드로다운 -20% 이내
- WebSocket 안정성 99%+ (재연결 포함)

### Production (4주 실전)
- 월 수익률 +15% 이상
- Sharpe Ratio 1.0+
- 자동 지갑 교체 동작 확인

---

*Design approved: 2026-03-21*
*Next step: Implementation plan via writing-plans skill*
