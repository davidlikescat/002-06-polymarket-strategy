# PDR: Polymarket 차익거래 봇

> Product Design Review | 2026-03-19
> 목표: 연 300% 수익 | 예측시장 비효율 탐지 자동화

---

## 1. 프로젝트 개요

### 1.1 목적
Polymarket 예측시장에서 가격 비효율(Mispricing)을 실시간 탐지하고,
Claude API를 활용해 차익거래를 자동 실행하는 봇 구축.

### 1.2 핵심 원칙
```
"예측하지 마라. 비효율을 찾아라."
```
- AI가 미래를 맞추는 것이 아님
- 시장 가격 vs 실제 확률 간 괴리를 포착하여 수익화
- 실시간 데이터 스캔 → 이상 감지 → 자동 액션

### 1.3 수익 목표

| 기간 | 목표 | 비고 |
|------|------|------|
| 월 평균 | +12% | 좋은 달 20~50%, 나쁜 달 -5~10% |
| 연 평균 | +300% | 복리 기준 |
| 일 평균 | +0.5% | 참고치 (매일 달성 목표 아님) |

---

## 2. 기술 환경 분석

### 2.1 Polymarket API 아키텍처

| API | Base URL | 인증 | 용도 |
|-----|----------|------|------|
| **Gamma API** | `gamma-api.polymarket.com` | 불필요 | 마켓 메타데이터, 이벤트 검색 |
| **CLOB API** | `clob.polymarket.com` | 읽기: 불필요 / 거래: L2 인증 | 오더북, 가격, 주문 관리 |
| **Data API** | `data-api.polymarket.com` | 불필요 | 포지션, 거래 내역, 리더보드 |
| **Bridge API** | `bridge.polymarket.com` | 필요 | 입출금 |

### 2.2 주요 엔드포인트

**시장 데이터 (인증 불필요)**
| 엔드포인트 | 용도 |
|-----------|------|
| `GET /book` | 단일 토큰 오더북 |
| `GET /books` | 다중 토큰 오더북 (배치) |
| `GET /price` | 현재 가격 |
| `GET /prices` | 다중 가격 (배치) |
| `GET /midpoint` | 중간 가격 |
| `GET /prices-history` | 가격 히스토리 |
| `GET /tick-size` | 시장 틱 사이즈 |

**거래 (L2 인증 필요)**
| 엔드포인트 | 용도 |
|-----------|------|
| `POST /order` | 단일 주문 |
| `POST /orders` | 배치 주문 (최대 15개) |
| `DELETE /order` | 주문 취소 |
| `DELETE /cancel-all` | 전체 취소 |
| `GET /orders` | 오픈 주문 조회 |
| `GET /trades` | 체결 내역 |

### 2.3 WebSocket (실시간 데이터)

| 채널 | URL | 인증 |
|------|-----|------|
| Market | `wss://ws-subscriptions-clob.polymarket.com/ws/market` | 불필요 |
| User | `wss://ws-subscriptions-clob.polymarket.com/ws/user` | 필요 |

**Market 채널 수신 데이터:**
- `book` - 오더북 업데이트
- `price_change` - 가격 변동
- `last_trade_price` - 최근 체결가
- `best_bid_ask` - 최우선 호가
- `market_resolved` - 시장 결과 확정

**하트비트:** 10초마다 `PING` 전송 필수 (미전송 시 연결 해제)

### 2.4 인증 체계

**2단계 인증 구조:**

```
L1 (지갑 서명) ──→ API Key 생성
                        │
L2 (HMAC-SHA256) ──→ 거래 실행
```

- **L1**: EIP-712 서명으로 지갑 소유 증명 → API 키 발급
- **L2**: apiKey + secret + passphrase로 HMAC 서명 → 모든 거래 요청

### 2.5 Rate Limits

| 대상 | 제한 |
|------|------|
| CLOB 시장 데이터 | 9,000 req / 10s |
| 오더북/가격 조회 | 1,500 req / 10s |
| 배치 가격 조회 | 500 req / 10s |
| 주문 제출 | 3,500 req / 10s (burst) |
| 주문 취소 | 3,000 req / 10s (burst) |
| Gamma 마켓 조회 | 300 req / 10s |

→ 30초 스캔 주기면 Rate Limit 문제 없음

### 2.6 블록체인 인프라

| 항목 | 값 |
|------|-----|
| 체인 | Polygon PoS (Chain ID: 137) |
| 담보 토큰 | USDC.e (Bridged USDC) |
| 토큰 표준 | ERC-1155 (Conditional Tokens) |
| 결제 방식 | 오프체인 매칭 + 온체인 정산 |
| 수수료 | Polygon L2 → 거의 0 |

### 2.7 Python SDK

```
pip install py-clob-client
```
- Python 3.9+
- 공식 Polymarket SDK
- 읽기/쓰기 모두 지원
- 주문 서명/제출 자동 처리

---

## 3. 지역 제한 (CRITICAL)

### 3.1 차단 국가 (33개)
미국, 영국, 프랑스, 독일, 이탈리아, 네덜란드, 벨기에, 호주,
러시아, 중국, 북한, 이란, 이라크, 쿠바, 시리아, 리비아 등

### 3.2 한국 상태
- **한국은 차단 목록에 없음** → 접속 및 거래 가능
- 단, VPN 사용 금지 정책 있음 (감지 시 계정 제한)

### 3.3 주의사항
- Polymarket은 CFTC(미국 상품선물거래위원회) 규제 대상
- 한국 금융당국의 별도 규제 가능성 모니터링 필요
- 예측시장 관련 한국 법규 확인 권장

---

## 4. 차익거래 전략 설계

### 4.1 비효율 유형

#### Type A: 단일 시장 비효율 (Single Market Mispricing)
```
조건: YES 가격 + NO 가격 ≠ $1.00
예시: YES=$0.45, NO=$0.50 → 합계=$0.95
실행: 양쪽 매수 → 결과 무관 $1.00 수령 → $0.05 확정 수익
리스크: 매우 낮음 (무위험 차익)
발생 빈도: 낮음 (빠르게 소멸)
```

#### Type B: 교차 시장 차익 (Cross-Market Arbitrage)
```
조건: 동일 이벤트가 복수 시장에서 다른 가격
예시: Polymarket YES=$0.60 vs Kalshi YES=$0.52
실행: Kalshi에서 매수 + Polymarket에서 반대 포지션
리스크: 중간 (결제 시점 차이, 플랫폼 리스크)
발생 빈도: 중간
⚠️ Phase 2에서 구현 (Kalshi 등 타 플랫폼 API 필요)
```

#### Type C: 정보 비대칭 차익 (Information Edge)
```
조건: 뉴스/데이터가 시장 가격에 미반영
예시: 공식 발표 직후 가격 미반영 (1~30초)
실행: 빠르게 진입 → 가격 수렴 시 청산
리스크: 높음 (판단 오류 가능)
발생 빈도: 이벤트 의존
⚠️ Claude API로 뉴스 분석 → 확신도 높을 때만
```

### 4.2 리스크 관리 규칙

#### 포지션 사이즈
| 유형 | 최대 비율 |
|------|----------|
| 단일 거래 (Type A/B) | 전체 자금의 5% |
| 단일 거래 (Type C, 확신도 90%+) | 전체 자금의 10% |
| 동시 오픈 포지션 합계 | 전체 자금의 30% |

#### 손절 규칙
| 조건 | 행동 |
|------|------|
| 단일 거래 -3% | 즉시 청산 |
| 일일 총 손실 -5% | 당일 거래 전면 중단 |
| 주간 총 손실 -10% | 48시간 거래 중단 |

#### 진입 조건 (모두 충족 필수)
- [ ] 괴리(Edge) ≥ 2%
- [ ] 일일 거래량 ≥ $10,000
- [ ] 이벤트 결과 확정까지 ≤ 72시간
- [ ] 동시 오픈 포지션 한도 미도달

#### 청산 조건 (하나라도 충족 시)
- [ ] 목표 수익 도달 (괴리의 70% 수렴)
- [ ] 손절 라인 도달
- [ ] 이벤트 결과 확정 1시간 전
- [ ] 새로운 정보로 판단 무효화

---

## 5. 시스템 아키텍처

### 5.1 전체 구조

```
┌─────────────────────────────────────────────────────────────┐
│                    Polymarket Arbitrage Bot                   │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐ │
│  │  Data Layer   │────▶│ Analysis     │────▶│ Execution    │ │
│  │  (Collector)  │     │ (Claude API) │     │ (Trader)     │ │
│  └──────────────┘     └──────────────┘     └──────────────┘ │
│        │                     │                     │         │
│        ▼                     ▼                     ▼         │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐ │
│  │  WebSocket    │     │  Prompt      │     │  Position    │ │
│  │  + REST API   │     │  Engine      │     │  Manager     │ │
│  └──────────────┘     └──────────────┘     └──────────────┘ │
│                              │                               │
│                              ▼                               │
│                       ┌──────────────┐                       │
│                       │  Risk        │                       │
│                       │  Manager     │                       │
│                       └──────────────┘                       │
│                              │                               │
│                              ▼                               │
│                       ┌──────────────┐                       │
│                       │  Logger /    │                       │
│                       │  Dashboard   │                       │
│                       └──────────────┘                       │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 모듈 구성

```
037_Polymarket_Arbitrage_Bot/
├── PDR.md                      # 본 문서
├── config/
│   ├── settings.py             # 환경설정, API 키, 리스크 파라미터
│   └── prompts/
│       ├── system_prompt.md    # Layer 1: 봇 두뇌
│       ├── scan_prompt.md      # Layer 2: 시장 분석
│       ├── execution_prompt.md # Layer 3: 매매 결정
│       └── monitor_prompt.md   # Layer 4: 포지션 모니터링
├── src/
│   ├── main.py                 # 엔트리포인트, 메인 루프
│   ├── data_collector.py       # Polymarket API 연동, WebSocket
│   ├── analyzer.py             # Claude API로 시장 분석
│   ├── executor.py             # 주문 실행, 포지션 관리
│   ├── risk_manager.py         # 리스크 관리, 손절 로직
│   ├── position_manager.py     # 포지션 추적, PnL 계산
│   └── logger.py               # 거래 로그, 성과 기록
├── tests/
│   └── test_analyzer.py        # 분석 로직 테스트
├── data/
│   ├── trades.jsonl            # 거래 기록
│   └── daily_report.jsonl      # 일일 리포트
├── requirements.txt
└── .env                        # API 키 (git 제외)
```

### 5.3 데이터 흐름

```
30초마다 반복:

1. data_collector.py
   ├── WebSocket: 실시간 가격/오더북 수신
   ├── Gamma API: 활성 마켓 목록 갱신 (5분마다)
   └── 출력: market_data_json

2. analyzer.py (Claude API 호출)
   ├── 입력: market_data_json
   ├── Layer 2 프롬프트 적용
   ├── Type A/B/C 기회 탐지
   └── 출력: opportunities_json (신뢰도 점수 포함)

3. risk_manager.py
   ├── 입력: opportunities_json + portfolio_state
   ├── Gate 1: 리스크 체크
   ├── Gate 2: 품질 체크
   ├── Gate 3: 타이밍 체크
   └── 출력: approved_trades[]

4. executor.py
   ├── 입력: approved_trades[]
   ├── CLOB API로 주문 실행
   ├── 체결 확인
   └── position_manager에 기록

5. position_manager.py (상시)
   ├── 오픈 포지션 모니터링
   ├── Layer 4 프롬프트로 청산 판단
   ├── 손절/익절 자동 실행
   └── PnL 실시간 계산

6. logger.py
   ├── 모든 거래 기록
   ├── 일일 성과 리포트
   └── 에러/경고 알림
```

---

## 6. 프롬프트 레이어 설계

### 6.1 Layer 1: 시스템 프롬프트 (봇의 두뇌)
- **역할**: 봇의 성격, 전략, 절대 규칙 정의
- **적용**: Claude API system message로 매 호출 시 포함
- **내용**: 비효율 유형 3가지, 리스크 관리 규칙, 진입/청산 조건

### 6.2 Layer 2: 분석 프롬프트 (시장 스캔)
- **역할**: market_data_json → opportunities_json 변환
- **주기**: 30초마다
- **분석 단계**: 가격 검증 → 확률 추정 → 유동성 체크 → 신뢰도 평가
- **출력**: JSON (market_id, type, edge_pct, confidence, direction 등)

### 6.3 Layer 3: 실행 프롬프트 (매매 결정)
- **역할**: 기회 → ENTER/SKIP 결정
- **Gate 시스템**: 리스크 → 품질 → 타이밍 (3개 모두 PASS 필요)
- **출력**: JSON (action, size, limit_price, take_profit, stop_loss 등)

### 6.4 Layer 4: 포지션 모니터링
- **역할**: 오픈 포지션 실시간 관리
- **판단**: 가격 변동 체크, 새 정보 체크, 시간 체크
- **출력**: JSON (HOLD/EXIT/ADJUST_STOP)

---

## 7. 기술 스택

| 영역 | 기술 | 이유 |
|------|------|------|
| 언어 | Python 3.11+ | Polymarket 공식 SDK 지원 |
| AI | Claude API (claude-sonnet-4-6) | 비용 효율 + 충분한 분석력 |
| Polymarket | py-clob-client | 공식 Python SDK |
| WebSocket | websockets / aiohttp | 실시간 데이터 수신 |
| 비동기 | asyncio | WebSocket + API 동시 처리 |
| 스케줄링 | APScheduler | 30초 스캔 주기 관리 |
| 데이터 | SQLite + JSONL | 거래 기록, 성과 추적 |
| 환경변수 | python-dotenv | API 키 관리 |
| 블록체인 | web3.py / eth-account | 지갑 서명, EIP-712 |

---

## 8. 필요 계정 및 준비물

| 항목 | 설명 | 비용 |
|------|------|------|
| Polymarket 계정 | 지갑 연동 필요 | 무료 |
| Polygon 지갑 | MetaMask 등 | 무료 |
| USDC.e | 초기 운영 자금 | 운영 자금 |
| Anthropic API Key | Claude API 호출용 | ~$0.003/1K input tokens (Sonnet) |
| 서버 | 24시간 가동 필요 | 클라우드 또는 로컬 |

### Claude API 비용 추정 (월)
```
분석 호출: 30초마다 = 2,880회/일
평균 입력: ~2,000 tokens, 출력: ~500 tokens
일일 비용: ~$5~10 (Sonnet 기준)
월 비용: ~$150~300
```

---

## 9. 개발 단계 (Phase)

### Phase 1: 데이터 수집 + 알림 봇 (1주)
```
목표: 자동매매 없이 기회 탐지만
- [ ] Polymarket API 연동 (Gamma + CLOB)
- [ ] WebSocket 실시간 데이터 수집
- [ ] Type A 비효율 자동 탐지
- [ ] 콘솔/로그로 기회 알림
- [ ] 기본 데이터 저장 (SQLite)
```

### Phase 2: Claude 분석 엔진 (1주)
```
목표: AI 기반 시장 분석 자동화
- [ ] Claude API 연동
- [ ] Layer 1~2 프롬프트 구현
- [ ] Type C 정보 비대칭 분석
- [ ] 신뢰도 점수 시스템
- [ ] 분석 결과 로깅
```

### Phase 3: 자동 매매 (1주)
```
목표: 소액으로 실제 거래 시작
- [ ] 지갑 연동 + L2 인증
- [ ] Layer 3 실행 프롬프트 구현
- [ ] 주문 제출/취소 자동화
- [ ] Layer 4 포지션 모니터링
- [ ] 리스크 관리 로직 구현
```

### Phase 4: 최적화 + 확장 (지속)
```
목표: 성과 분석 및 전략 개선
- [ ] 백테스팅 프레임워크
- [ ] 일일/주간 성과 리포트
- [ ] 프롬프트 튜닝 (승률/수익률 기반)
- [ ] Type B 교차 시장 확장 (Kalshi 등)
- [ ] 대시보드 구축
```

---

## 10. 리스크 및 주의사항

### 10.1 기술적 리스크
| 리스크 | 영향 | 대응 |
|--------|------|------|
| API 장애 | 주문 미체결/중복 | 재시도 로직 + 멱등성 보장 |
| WebSocket 끊김 | 데이터 누락 | 자동 재연결 + REST 폴백 |
| Claude API 지연 | 기회 놓침 | 타임아웃 설정 + 캐시 |
| 블록체인 지연 | 정산 지연 | Polygon L2로 최소화 |

### 10.2 시장 리스크
| 리스크 | 영향 | 대응 |
|--------|------|------|
| 유동성 고갈 | 슬리피지 증가 | 유동성 최소 기준 설정 |
| 봇 경쟁 심화 | 차익 기회 감소 | 다중 전략 + 시장 확장 |
| 극단적 이벤트 | 대규모 손실 | 일일/주간 손절 한도 |
| 시장 결과 분쟁 | 정산 지연 | UMA Oracle 분쟁 모니터링 |

### 10.3 규제 리스크
| 리스크 | 영향 | 대응 |
|--------|------|------|
| 한국 규제 변경 | 접속 차단 가능 | 규제 동향 모니터링 |
| Polymarket ToS 변경 | 봇 제한 가능 | ToS 주기적 확인 |
| 세금 이슈 | 수익 과세 | 거래 기록 철저히 보관 |

### 10.4 자금 리스크
- 스마트컨트랙트 해킹 리스크 (Polymarket은 ChainSecurity 감사 완료)
- USDC 디페깅 리스크 (극히 낮지만 존재)
- 운영 자금 전액 손실 가능성 → 감내 가능한 금액만 투입

---

## 11. 성공 지표 (KPI)

| 지표 | 목표 | 측정 주기 |
|------|------|----------|
| 월 수익률 | +12% 이상 | 월 |
| 승률 | 60% 이상 | 주 |
| 최대 낙폭 (MDD) | -15% 이내 | 일 |
| 일일 거래 횟수 | 5~30회 | 일 |
| Claude API 비용 대비 수익 | 10:1 이상 | 월 |
| 시스템 가동률 | 99% 이상 | 월 |

---

## 12. 다음 단계

**즉시 시작: Phase 1 (데이터 수집 + 알림 봇)**

```
1. .env 설정 (Anthropic API Key)
2. Polymarket Gamma API 연동 → 활성 마켓 목록 수집
3. CLOB API 연동 → 가격/오더북 실시간 수집
4. Type A 비효율 탐지 로직 구현
5. 콘솔 알림으로 기회 확인
```

Phase 1은 자금 투입 없이 데이터만 수집하므로 리스크 제로.
실제 시장 데이터를 보면서 전략을 검증한 후 Phase 2로 진행.
