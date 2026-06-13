# Polymarket 차익거래 봇 설계 문서

> 2026-03-20 | 브레인스토밍 결과

---

## 1. 요구사항 확정

| 항목 | 결정 |
|------|------|
| 아키텍처 | launchd + Claude CLI (구독 기반, API 비용 $0) |
| 모드 | 완전자동 (무인 24/365) |
| 전략 | Type C(정보 비대칭) 중심 — Type A는 비활성 (코드 존재, 참조용) |
| 실행 환경 | 로컬 Mac 24/365 |
| 디스코드 | 리포트 전용 (웹훅) |
| 초기 자금 | $100~500 (테스트) |
| 구독 | Claude Max $100/월 |
| 수익 목표 | 연 300% (월 평균 12%, 일 평균 0.5%) |

---

## 2. 아키텍처

```
┌──────────────────────────────────────────────────────────┐
│                    macOS launchd                          │
│              com.polybot.scanner.plist                    │
│                  (30분마다 트리거)                           │
└─────────────────────┬────────────────────────────────────┘
                      ▼
┌──────────────────────────────────────────────────────────┐
│                  scanner.py (메인)                         │
│                                                           │
│  1. Polymarket REST API → 시장 데이터 수집 (~200개)          │
│  2. Type A 체크 (비활성 — 코드 존재하나 scanner 미호출)       │
│  3. Type C 체크 (Claude CLI 호출, 핵심 전략)                │
│     └── 분석적합성 점수로 상위 30개 선별                      │
│     └── claude -p ... --model sonnet --max-turns 5         │
│     └── confidence ≥ 75 & edge ≥ 5% → 자동 매매            │
│  4. 오픈 포지션 모니터링 → 손절/익절 체크                     │
│  5. 리스크 매니저 → 일일/주간 한도 체크                       │
│  6. 디스코드 웹훅 → 거래 결과/리포트 전송                     │
└──────────────────────────────────────────────────────────┘
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
   ┌───────────┐ ┌────────┐ ┌──────────┐
   │ Polymarket │ │ Claude │ │ Discord  │
   │ CLOB API   │ │  CLI   │ │ Webhook  │
   │ + Gamma    │ │        │ │          │
   └───────────┘ └────────┘ └──────────┘
```

### 핵심 설계 결정

| 결정 | 이유 |
|------|------|
| launchd (cron 아님) | macOS 네이티브, 슬립 복귀 시 자동 재개, 로그 관리 내장 |
| REST API (WebSocket 아님) | 30분 주기면 REST로 충분. WebSocket은 복잡도만 증가 |
| Claude CLI `--output-format json --model sonnet` | 구조화된 응답 파싱 가능. 구독 기반 $0 추가 비용 |
| 디스코드 웹훅 (봇 아님) | 리포트 전송만이면 웹훅이 가장 단순. 봇 서버 불필요 |
| SQLite | 파일 기반, 서버 불필요, 거래 기록/상태 영구 저장 |

---

## 3. 파일 구조

```
002-6_Polymarket_Bot/
├── PDR.md
├── docs/
│   ├── strategy.md                 # 트레이딩 전략 문서
│   └── plans/
├── config/
│   ├── __init__.py
│   ├── settings.py                 # 리스크 파라미터, 임계값
│   └── prompts/
│       └── scan_prompt.md          # Type C 시장 분석 프롬프트
├── src/
│   ├── __init__.py
│   ├── scanner.py                  # 메인 엔트리포인트 (launchd가 호출)
│   ├── market_data.py              # Polymarket API 데이터 수집
│   ├── type_a_detector.py          # Type A 무위험 차익 탐지 (비활성, 참조용)
│   ├── type_c_analyzer.py          # Type C 분석 (Claude CLI 호출)
│   ├── trader.py                   # 주문 실행 (py-clob-client)
│   ├── risk_manager.py             # 손절/한도 관리
│   ├── position_store.py           # SQLite 포지션/거래 기록
│   ├── discord_reporter.py         # 디스코드 웹훅 알림
│   └── dashboard.py                # Flask 웹 대시보드 (포트 5050)
├── tests/
├── data/
│   ├── bot.db                      # SQLite
│   └── scanner.lock                # 동시 실행 방지 lock 파일
├── logs/
├── launchd/
│   ├── com.polybot.scanner.plist   # macOS scanner 서비스
│   └── com.polybot.dashboard.plist # macOS dashboard 서비스
├── requirements.txt
├── .env
├── setup.sh
├── start.sh
├── stop.sh
└── run_dashboard.sh
```

---

## 4. 데이터 흐름 (30초 사이클)

```
scanner.py 실행 (launchd 30분마다)
│
├─ Step 1: 상태 체크 + PnL 리셋
│  └── SQLite → 오늘 PnL, 오픈 포지션, 주간 손실
│  └── lock 파일로 동시 실행 방지 (fcntl)
│  └── 자정 UTC → 일일 PnL 리셋, 월요일 → 주간 PnL 리셋
│  └── 지갑 잔고 동기화 (실거래 모드 시)
│  └── 일일 -5% 또는 주간 -10% 도달? → 즉시 종료
│
├─ Step 2: 시장 데이터 수집
│  └── Gamma API → 활성 마켓 ~200개 (5분 캐시)
│  └── CLOB API → 각 마켓 YES/NO 가격 (배치 + 개별 폴백)
│
├─ Step 3: Type C 분석 (Claude CLI, 핵심 전략)
│  └── 필터: 거래량 ≥ $3K, 마감까지 ≤ 336시간
│  └── 분석적합성 점수 (가격대, 시간, 니치 점수) 상위 30개
│  └── claude -p ... --model sonnet --max-turns 5 --output-format json
│  └── ANTHROPIC_API_KEY 제거 → Max Plan 구독 사용 ($0)
│  └── confidence ≥ 75 & edge ≥ 5% 기회만 추출
│
├─ Step 4: 리스크 게이트
│  └── 동시 포지션 100% 미만?
│  └── 단건: 기본 5%, 확신도 90%+ 시 20%
│  └── 모두 PASS → 주문 실행
│
├─ Step 5: 주문 실행
│  └── py-clob-client → CLOB API POST /order
│  └── 체결 확인 → SQLite에 기록
│
├─ Step 6: 포지션 모니터링
│  └── 오픈 포지션 각각 체크
│  └── 손절(-8%) 도달? → 즉시 매도 청산
│  └── 익절(잔여 거리의 70% 수렴) 도달? → 청산
│  └── 이벤트 결과 1시간 전? → 청산
│  └── Type A 포지션: 손절 없음 (결과 시 보장 $1), 타임아웃만 적용
│
└─ Step 7: 리포트
   └── 스캔 시작/완료 → 디스코드 전송
   └── 기회 발견 / 리스크 거절 → 즉시 전송
   └── 포지션 현황 → 매 스캔마다 전송
   └── 매 정시 → 상태 요약 전송
   └── 긴급 (손절, 한도 도달) → 즉시 전송
```

---

## 5. Claude CLI 호출 방식

```python
import subprocess, json, os

def analyze_with_claude(market_data: list, prompt_text: str) -> dict:
    full_prompt = f"{prompt_text}\n\n## 시장 데이터\n\n{json.dumps(market_data, indent=2)}"
    # ANTHROPIC_API_KEY 제거하여 Max Plan 구독(무료) 사용
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    result = subprocess.run(
        ["claude", "-p", full_prompt, "--output-format", "json",
         "--max-turns", "5", "--model", "sonnet"],
        capture_output=True, text=True, timeout=600, env=env
    )
    return json.loads(result.stdout)
```

### 호출 최적화

| 상황 | Claude CLI 호출 | 이유 |
|------|----------------|------|
| Type A 탐지 | 호출 안 함 (비활성) | 단순 수학 계산, 기회 희박 |
| Type C 분석 | 호출함 (30분마다) | 시장 분석 + 웹검색 필요 |
| 포지션 모니터링 | 호출 안 함 | 가격 비교만 (수학) |
| 일일 한도 도달 시 | 호출 안 함 | 전체 스킵 |

예상 일일 호출: ~48회 (30분 × 48 = 24시간). Max $100 플랜 충분.

---

## 6. 리스크 매니저

### 자동 보호 체계

```
거래 요청
  → 봇 정지 상태? → YES → 거부
  → 일일 PnL ≤ -5%? → YES → 24시간 중단
  → 주간 PnL ≤ -10%? → YES → 48시간 중단
  → 오픈 포지션 ≥ 100%? → YES → 거부
  → 단건 사이즈 체크:
    → Type C + 확신도 90%+ → 20%까지 허용
    → 그 외 → 5%로 자동 축소
  → 모두 통과 → 거래 승인
```

### 자동 청산 트리거

| 트리거 | 조건 | 행동 |
|--------|------|------|
| 손절 | 현재가 ≤ stop_loss 가격 (진입가 × 0.92) | 즉시 매도 청산 |
| 익절 | 현재가 ≥ take_profit (진입가 + 잔여거리 × 70%) | 즉시 매도 청산 |
| 타임아웃 | 이벤트 결과 1시간 전 | 즉시 청산 |
| 일일 한도 | 일일 PnL ≤ -5% | 24시간 거래 중단 |
| 주간 한도 | 주간 PnL ≤ -10% | 48시간 거래 중단 |

### $500 기준 금액

| 파라미터 | 비율 | 금액 |
|----------|------|------|
| 단건 기본 | 5% | $25 |
| Type C 단건 (확신 90%+) | 20% | $100 |
| 동시 오픈 한도 | 100% | $500 |
| 일일 손절 | -5% | -$25 |
| 주간 손절 | -10% | -$50 |

---

## 7. SQLite 스키마

```sql
-- 마켓 캐시 (5분마다 갱신)
markets (
    market_id TEXT PRIMARY KEY,
    title TEXT,
    yes_token_id TEXT,
    no_token_id TEXT,
    yes_price REAL,
    no_price REAL,
    volume_24h REAL,
    end_date TEXT,
    updated_at TEXT
)

-- 포지션
positions (
    id INTEGER PRIMARY KEY,
    market_id TEXT,
    type TEXT,              -- 'A' or 'C'
    direction TEXT,         -- 'BUY_YES', 'BUY_NO', 'BOTH'
    entry_price REAL,
    current_price REAL,
    size_usdc REAL,
    size_pct REAL,
    take_profit REAL,
    stop_loss REAL,
    status TEXT,            -- 'open', 'closed_profit', 'closed_loss', 'closed_timeout'
    pnl REAL,
    reasoning TEXT,
    opened_at TEXT,
    closed_at TEXT
)

-- 주문 기록
orders (
    id INTEGER PRIMARY KEY,
    position_id INTEGER,
    order_id TEXT,
    side TEXT,
    token_id TEXT,
    price REAL,
    amount REAL,
    status TEXT,
    created_at TEXT,
    filled_at TEXT
)

-- 일일 성과
daily_pnl (
    date TEXT PRIMARY KEY,
    total_pnl REAL,
    total_trades INTEGER,
    wins INTEGER,
    losses INTEGER,
    balance REAL
)

-- 봇 상태 (단일 행)
bot_state (
    id INTEGER PRIMARY KEY DEFAULT 1,
    balance REAL,
    daily_pnl REAL,
    weekly_pnl REAL,
    is_halted INTEGER,
    halt_reason TEXT,
    halt_until TEXT,
    last_scan_at TEXT
)
```

---

## 8. 디스코드 리포트 형식

### 거래 체결 (즉시)
```
🟢 BUY 체결
마켓: Will Trump sign crypto EO?
타입: Type A (무위험 차익)
사이즈: $25 (5%)
진입가: YES=$0.45 + NO=$0.50 = $0.95
예상 수익: $1.32 (5.3%)
```

### 손절 (즉시)
```
🔴 손절 청산
마켓: Will Fed cut rates?
손실: -$7.50 (-3.0%)
일일 PnL: -$12.30 (-2.5%)
```

### 정시 상태 (매 시간)
```
📊 상태 리포트 (14:00)
일일 PnL: +$8.50 (+1.7%)
오픈 포지션: 2건 ($45)
오늘 거래: 5건 (승 3 / 패 2)
```

### 일일 마감 (자정)
```
📈 일일 마감 (2026-03-20)
총 PnL: +$15.20 (+3.0%)
총 거래: 12건 (승률 58%)
누적 PnL: +$42.80 (+8.6%)
잔고: $542.80
```

### 긴급 경고 (즉시)
```
🚨 긴급: 일일 손실 한도 도달
일일 PnL: -$25.00 (-5.0%)
조치: 당일 거래 전면 중단
```

---

## 9. launchd 설정

```xml
com.polybot.scanner.plist:
  Label: com.polybot.scanner
  Program: python3
  Arguments: [python3, /path/to/src/scanner.py]
  StartInterval: 1800 (30분)
  RunAtLoad: true
  KeepAlive: false
  StandardOutPath: logs/launchd_stdout.log
  StandardErrorPath: logs/launchd_stderr.log

com.polybot.dashboard.plist:
  Label: com.polybot.dashboard
  Program: python3
  Arguments: [python3, /path/to/src/dashboard.py, --port, 5050]
  RunAtLoad: true
  KeepAlive: true
```

관리 명령어:
```bash
launchctl load ~/Library/LaunchAgents/com.polybot.scanner.plist    # 시작
launchctl unload ~/Library/LaunchAgents/com.polybot.scanner.plist  # 중지
launchctl list | grep polybot                                       # 상태
```

---

## 10. 초기 셋업 순서

```
1. Polymarket 계정 생성 + MetaMask 지갑 연결
2. USDC.e 입금 ($100~500)
3. .env 설정 (POLYGON_PRIVATE_KEY, DISCORD_WEBHOOK_URL)
4. pip install -r requirements.txt
5. python src/scanner.py --init    (DB 초기화 + API 테스트)
6. python src/scanner.py --dry-run (매매 없이 시뮬레이션)
7. launchctl load ...              (실전 가동)
```

dry-run 모드로 1~3일 검증 후 실전 전환.
