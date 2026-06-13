# Polymarket 트레이딩 봇 갭 분석 보고서

**분석 일자**: 2026-03-21
**분석 대상**: PDR (Product Design Review) vs. 유튜브 영상 23개 (한국어 번역본) vs. 현재 소스 코드
**분석자**: Senior Analyst (AI-Assisted)

---

## 1. TOP 10: PDR에 없는 핵심 전략 및 인사이트

### 1위: 카피 트레이딩 (Copy Trading) — 우선순위: CRITICAL

**출처**: 23개 영상 중 12개 이상에서 핵심 전략으로 언급
**PDR 커버리지**: 전무
**현재 코드**: 미구현

카피 트레이딩은 영상 전체를 관통하는 가장 지배적인 전략이다. 수익성 높은 트레이더(내부자, 고수)의 지갑 주소를 추적하여 동일한 거래를 자동 복제하는 방식이다. 속도가 핵심이며, same-block(2초) 복제가 최고 수준이다.

- **Polybot**: 테스트 기준 6초 (최고속)
- **PolyCop**: same-block 복제 가능, Telegram 기반
- **Tradeox**: 8초
- **PolyQu**: 12초

PDR의 Type A/B/C 전략만으로는 시장에서 경쟁력이 부족하며, 카피 트레이딩은 독립적 수익원이자 다른 전략(내부자 추적)과 시너지를 낸다.

---

### 2위: 내부자 추적 및 탐지 (Insider Tracking) — 우선순위: CRITICAL

**출처**: Trump_Insider, Netflix_Insider, The_Lazy_Way, I_Created_A_Bot 등 7개 이상
**PDR 커버리지**: 전무
**현재 코드**: 미구현

Polymarket은 주식시장과 달리 내부자 거래에 대한 법적 규제가 없다. 온체인 데이터로 지갑을 추적할 수 있어 내부자 탐지가 가능하다.

**탐지 패턴**:
- 신규 지갑이 특정 마켓에만 집중 대량 매수
- 7-8센트 수준의 극저가에서 대규모 포지션 구축
- 점진적 포지션 빌딩 (한 번에 올인하지 않고 나눠서 매수)
- 단일 카테고리/마켓에만 집중하는 전문가 패턴

**분석 도구**: HashDive의 Unusual Trades, Poly Tracker, Recon(recon.trade)

---

### 3위: 본드 매수 + APY 전략 (Bond/Guaranteed Results) — 우선순위: HIGH

**출처**: Making_6300_APY, How_To_Always_Win, Polymarket_Airdrop 등
**PDR 커버리지**: 전무
**현재 코드**: 미구현

95% 이상 확실한 결과에 투자하여 1-5%의 보장된 수익을 얻는 전략. 복리로 계산하면 일일 1% 수익 = 연 3,700% APY.

- "NORAD가 산타를 추적할 것인가?" 같은 거의 확실한 마켓에 95센트에 매수 → $1 정산 → 5% 수익
- 리스크: 규칙 해석 오류 (예: "추적"의 정의가 다를 수 있음)
- 마켓 규칙을 꼼꼼히 읽는 것이 핵심 엣지

---

### 4위: WebSocket 펜딩 트랜잭션 모니터링 — 우선순위: HIGH

**출처**: Day_2_Vibe_Coding, Vibe_Coding_Part_1, Front_Running 등
**PDR 커버리지**: WebSocket 스펙은 존재하나 펜딩 트랜잭션 활용은 없음
**현재 코드**: WebSocket 미구현 (REST API만 사용)

PDR에는 WebSocket 채널(`market`, `user`) 명세가 있으나, 현재 `market_data.py`는 REST API만 사용한다. 영상에서는 WebSocket `last_trade_price` 이벤트 구독으로 미확인(pending) 거래를 감지하고, RPC를 통해 트랜잭션 해시에서 maker/taker 지갑을 디코딩하는 기법을 설명한다.

```
WebSocket → last_trade_price 이벤트 → TX hash 추출 →
RPC decoding → maker/taker 지갑 식별 → 카피 트레이딩 실행
```

전용 Polygon 노드(Chainstack) 비용: ~$1,300/월

---

### 5위: Resolution Scanner (정산 스캐너) — 우선순위: HIGH

**출처**: Making_6300_APY, How_To_Always_Win
**PDR 커버리지**: 전무
**현재 코드**: 미구현

마켓 정산(resolution) 제안이 블록체인에 기록되는 시점과 UI에 반영되는 시점 사이의 시차를 이용한다. 블록체인에서 정산 제안을 먼저 감지하면, UI 업데이트 전에 마지막 1-5%의 보장된 수익을 캡처할 수 있다.

- UMA 오라클의 `proposePrice` 트랜잭션 모니터링
- 정산 제안 → 2시간 이의 제기 기간 → 최종 정산
- 이 2시간 동안 98-99센트에 매수하여 $1 정산 수익

---

### 6위: 에어드롭 파밍 (Airdrop Farming) — 우선순위: HIGH

**출처**: The_Polymarket_Airdrop, Making_6300_APY
**PDR 커버리지**: 전무
**현재 코드**: 미구현

Polymarket CMO가 토큰 출시를 확인했으며, 거래 볼륨이 에어드롭 배분의 핵심 기준이 될 것으로 예상된다.

- **목표 볼륨**: $50,000 이상
- **무위험 볼륨 축적**: 본드 전략(95%+ 확실한 마켓)으로 거래 볼륨을 쌓으면서 동시에 수익도 확보
- **Liquidity Rewards**: 유동성 공급에 대한 보상 프로그램 존재
- 에어드롭 보상 + 본드 수익 + 유동성 보상의 트리플 수익 구조

---

### 7위: 분쟁 트레이딩 (Dispute Trading) — 우선순위: MEDIUM

**출처**: I_Created_A_Bot, How_To_Always_Win
**PDR 커버리지**: 전무
**현재 코드**: 미구현

마켓 정산 결과에 이의가 제기될 때, 규칙 해석의 차이로 가격이 급변하는 상황을 이용한다.

- 예시: 엡스타인(Epstein) 파일 공개 마켓에서 "공개"의 정의에 대한 분쟁 → 100%+ 수익 기회
- 마켓 규칙을 정확히 읽고, 정산 기준을 이해하는 것이 핵심
- UMA 오라클의 분쟁 제기 모니터링 필요

---

### 8위: Up/Down 마켓 봇 트레이딩 — 우선순위: MEDIUM

**출처**: I_Found_Traders_Who_Make_145k
**PDR 커버리지**: 전무
**현재 코드**: 미구현

15분 단위 암호화폐 가격 예측 마켓에서 봇을 사용하여 거래한다. 가격 오라클 프론트러닝으로 일일 ~$3,500 수익 보고.

- PvP(Player vs Player) 특성: 봇 간 경쟁이 심화되면 수익 감소
- 가격 오라클의 데이터 소스를 먼저 확인하여 결과를 예측
- 높은 기술적 난이도, 전용 인프라 필요

---

### 9위: AI 에이전트 자동화 (Claude Code / ClawdBot) — 우선순위: MEDIUM

**출처**: I_Turned_ClawdBot, I_Used_CIA_Spyware
**PDR 커버리지**: Claude API 사용은 있으나 에이전트 자동화는 없음
**현재 코드**: `type_c_analyzer.py`에서 Claude CLI 사용 (제한적)

Mac Mini에서 Claude Code를 24/7 실행하여:
- 트위터 분석 및 시장 감성 모니터링
- 대시보드 자동 생성 (vibe coding)
- 지갑 추적 봇 구축
- 3-tier 메모리 시스템 (단기/중기/장기)을 활용한 컨텍스트 유지

현재 코드의 `type_c_analyzer.py`는 Claude CLI를 subprocess로 호출하여 개별 분석만 수행. 에이전트로서의 자율적 행동, 지속적 모니터링, 메모리 시스템은 미구현.

---

### 10위: 프론트러닝 불가능성 및 대안 전략 — 우선순위: HIGH (리스크)

**출처**: I_Tried_Front_Running
**PDR 커버리지**: 전무
**현재 코드**: 해당 없음

**핵심 발견**: Polymarket에서 프론트러닝은 불가능하다. 온체인 거래 실행은 admin 주소만 가능하기 때문이다. 그러나:
- 멤풀(mempool) 모니터링으로 same-block 카피 트레이딩은 가능 (2초)
- 전용 Polygon 노드 필요 (Chainstack ~$1,300/월)
- 제로 다운타임 WebSocket 스위칭 기법으로 연결 안정성 확보

이는 PDR의 전략 설계에 근본적인 제약 조건을 추가해야 함을 의미한다.

---

## 2. 영상별 인사이트 테이블

| # | 영상 제목 | 핵심 전략 | PDR 보충 필요 | 우선순위 |
|---|----------|----------|-------------|---------|
| 1 | The Lazy Way To Make $500/DAY On PolyMarket | Poly Tracker로 마켓 전문가 트레이더 탐지, 카테고리별 카피 트레이딩 | 내부자 탐지 모듈, 카테고리 필터링 | HIGH |
| 2 | Netflix Insider Makes $50k/month | HashDive 분석 (Sharpe Ratio, Smart Score), Polybot 카피 트레이딩, 보유 기간 중요성 | 지갑 분석 지표, 카피 트레이딩 모듈 | CRITICAL |
| 3 | I Turned ClawdBot into My Polymarket Slave | Claude Code로 Mac Mini 24/7 자동화, vibe coding 대시보드, 트위터 분석 | AI 에이전트 아키텍처 확장, 소셜미디어 분석 | MEDIUM |
| 4 | I Found Traders Who Make $145k/month | Up/Down 마켓 봇, 가격 오라클 프론트러닝, PvP vs PvE 시장 분석 | Up/Down 전략 모듈, 오라클 모니터링 | MEDIUM |
| 5 | Making 6300% APY Buying Bonds | 본드 전략 (95%+ 확실 마켓), Resolution Scanner, 일일 복리 | 본드 전략 모듈, 정산 스캐너 | HIGH |
| 6 | The Polymarket Airdrop Will Print Millionaires | 에어드롭 파밍, 본드로 무위험 볼륨 축적, Liquidity Rewards | 에어드롭 최적화, 볼륨 추적 | HIGH |
| 7 | Day 2 Vibe Coding The Fastest Copy Trading Bot | WebSocket 펜딩 트레이드, Safe Wallet 설정, Fill or Kill, Redis, 99c 리밋 셀 자동화 | WebSocket 구현, Safe Wallet, 자동 매도 | CRITICAL |
| 8 | I Found The Fastest PolyMarket Copy Trading Bot | 카피 트레이딩 봇 속도 비교 (Polybot 6s > Tradeox 8s > PolyQu 12s) | 봇 벤치마크 기준, 속도 최적화 | HIGH |
| 9 | I Created A Bot That Finds Insiders | 내부자 트래커 봇 (점진적 포지션 빌딩 탐지), 분쟁 트레이딩 | 내부자 탐지 알고리즘, 분쟁 모니터링 | HIGH |
| 10 | PolyCop Setup Guide | PolyCop same-block 카피, 자동 TP/SL, 리밋 오더 카피 | 카피 트레이딩 인프라, TP/SL 자동화 | HIGH |
| 11 | Vibe Coding Part 1 - Insane Speed | WebSocket `last_trade_price` 구독, RPC 디코딩 maker/taker, 제로 다운타임 스위칭 | WebSocket 아키텍처 상세, RPC 통합 | CRITICAL |
| 12 | I Tried Front Running On PolyMarket | 프론트러닝 불가 (admin-only 실행), mempool 카피 트레이딩 가능, Chainstack 노드 | 기술적 제약 문서화, 인프라 비용 | HIGH |
| 13 | How To Always Win at PolyMarket | 보장된 결과 트레이딩, 규칙 읽기 엣지, NORAD 사례 분석 | 마켓 규칙 파서, 보장 결과 필터 | MEDIUM |
| 14 | Trump Insider Venezuela $500k | $436K 내부자 거래 사례, HashDive 이상 거래, 온체인 추적 | 이상 거래 알림, 사례 분석 DB | HIGH |
| 15 | I Used CIA Spyware (Moltbook) | AI 에이전트 소셜 네트워크, 3-tier 메모리, 어텐션 이코노미 | 멀티 에이전트 아키텍처, 소셜 분석 | LOW |
| 16 | The NEW Way to Trade using PolyBot | Polybot 전체 설정, Ludicrous 모드, 자동 프리셋 (Conservative: +30% TP / -20% SL), Discover 기능 | 카피 트레이딩 파라미터 최적화 | HIGH |
| 17 | How I'm Copy Trading On Polymarket ($50→$103) | 실제 카피 트레이딩 성과 (1주일 $50→$103), 트레이더 선별 기준 | 실전 벤치마크, ROI 추적 | MEDIUM |
| 18 | Polymarket Insider Exposed New Strategy | Relay Link Bridge 온체인 분석, Polygon Scan 추적, 카운터 트레이딩 (패자 역추적) | 온체인 분석 도구 통합, 카운터 전략 | MEDIUM |
| 19 | This Polymarket Bot Makes $3,500/Day | Up/Down 봇 상세, 가격 오라클 데이터 소스, 자동화 설정 | Up/Down 봇 아키텍처 | MEDIUM |
| 20 | I Found The #1 Polymarket Copy Trader | 최고 성과 트레이더 분석, 포트폴리오 구성, 리스크 분산 | 트레이더 랭킹 시스템 | MEDIUM |
| 21 | Copy Trading LIVE on Polymarket | 라이브 카피 트레이딩 시연, 실시간 의사결정, 리스크 관리 실전 | 실시간 모니터링 UI | MEDIUM |
| 22 | I Built an Insider Scanner for Polymarket | 커스텀 내부자 스캐너, 신규 지갑 감지, 대량 매수 패턴 | 스캐너 알고리즘, 알림 시스템 | HIGH |
| 23 | Polymarket Strategy Guide Complete | 종합 전략 가이드, 리스크 관리, 포트폴리오 다각화 | 전략 통합 프레임워크 | MEDIUM |

---

## 3. PDR 보충 권고사항

### 3.1 프로젝트 개요 섹션 (Section 1)

**추가 필요**:
- 프로젝트 범위를 Type A/B/C 아비트리지에서 **5대 전략 카테고리**로 확장:
  1. 아비트리지 (기존 Type A/B/C)
  2. 카피 트레이딩 (내부자/고수 추적)
  3. 본드/보장 수익 전략
  4. 정산/분쟁 트레이딩
  5. 에어드롭 최적화
- 수익 목표 재설정: 300% → 전략별 목표 분리 (아비트리지 300%, 카피 트레이딩 별도, 본드 APY 별도)

### 3.2 API 아키텍처 섹션 (Section 2)

**추가 필요**:
- **WebSocket 펜딩 트랜잭션 활용 아키텍처**: 현재 PDR에 WebSocket 채널 스펙은 있으나, `last_trade_price` 이벤트에서 pending(미확인) 거래를 감지하는 플로우가 없음
- **RPC 트랜잭션 디코딩**: TX hash → maker/taker 지갑 주소 추출 파이프라인
- **전용 Polygon 노드 인프라**: Chainstack 등 전용 노드 프로바이더 명세 ($1,300/월 비용)
- **UMA 오라클 모니터링**: `proposePrice` 트랜잭션 구독으로 정산 이벤트 사전 감지

### 3.3 인증 섹션 (Section 3)

**추가 필요**:
- **Safe Wallet 설정 절차 상세화**: 현재 PDR에 L1/L2 인증은 있으나, Safe Wallet(gasless 거래)의 초기화 스크립트, API 키 생성 절차가 누락
- CLOB API 키가 Safe Wallet 기반일 때 `signature_type=1` 설정 명시

### 3.4 블록체인 인프라 섹션 (Section 5)

**추가 필요**:
- **Conditional Token Framework (CTF)**: ERC-1155 토큰 표준의 상세 설명 및 position ID 계산 로직
- **온체인 분석 도구 통합**: Polygon Scan, Relay Link Bridge를 통한 지갑 자금 흐름 추적
- **Admin-only 실행 제약**: Polymarket의 온체인 거래 실행이 admin 주소에 의해서만 이루어지는 구조적 제약 문서화 → 프론트러닝 불가능 확인

### 3.5 전략 섹션 (Section 6) — 대폭 확장 필요

**Type D 추가: 카피 트레이딩**
```
전략명: Type D - Copy Trading
트리거: 고수익 트레이더의 새 포지션 감지
실행: 동일 마켓에 동일 방향 주문 (same-block 목표)
리스크: 슬리피지, 타이밍 지연, 트레이더 전략 변경
파라미터:
  - max_copy_delay: 6초 (Polybot 기준)
  - min_trader_sharpe: 1.0
  - min_trader_roi: 20%
  - max_copy_size_pct: 3% of balance
  - auto_tp: +30%
  - auto_sl: -20%
```

**Type E 추가: 본드/보장 수익**
```
전략명: Type E - Bond/Guaranteed Returns
트리거: 95%+ 확률 마켓 감지 (가격 ≥ 0.95)
실행: 최대 크기로 매수, 정산까지 홀드
리스크: 규칙 해석 오류, Black Swan
파라미터:
  - min_probability: 0.95
  - max_days_to_resolution: 30
  - min_expected_return: 1%
```

**Type F 추가: 정산/분쟁 트레이딩**
```
전략명: Type F - Resolution/Dispute Trading
트리거: UMA 오라클 정산 제안 감지 또는 분쟁 발생
실행: 정산 방향으로 매수 (98-99센트에)
리스크: 분쟁 결과 뒤집힘
파라미터:
  - min_settlement_confidence: 0.98
  - dispute_window_hours: 2
```

### 3.6 리스크 관리 섹션 (Section 7)

**추가 필요**:
- **카피 트레이딩 리스크**: 복제 지연으로 인한 슬리피지, 트레이더의 전략 변경, 동시 복제자 증가에 따른 가격 영향
- **프론트러닝 불가능 제약**: admin-only 온체인 실행으로 인해 전통적 프론트러닝은 구조적으로 불가능
- **내부자 거래 법적 리스크**: Polymarket은 현재 내부자 거래 규제가 없으나, 향후 규제 변경 가능성
- **에어드롭 불확실성**: 토큰 출시 시기, 배분 기준이 미확정
- **PvP 시장 리스크**: Up/Down 마켓은 봇 간 제로섬 경쟁 → 수익 감소 추세

### 3.7 시스템 아키텍처 섹션 (Section 8)

**추가 필요**:
- **WebSocket 실시간 데이터 파이프라인**: 현재 REST 폴링(30초) → WebSocket 이벤트 드리븐으로 전환
- **Redis 캐시 레이어**: 포지션, 트레이더 데이터, 마켓 상태의 인메모리 캐싱
- **멀티 전략 오케스트레이터**: Type A~F 전략을 동시 실행하는 이벤트 루프
- **지갑 추적 서비스**: 대상 지갑 목록 관리, 실시간 거래 모니터링, 알림 파이프라인

### 3.8 개발 단계 섹션 (Section 10)

**Phase 수정 제안**:
```
Phase 1 (현재): Type C 분석 + Type A 감지 (완료)
Phase 2 (신규): WebSocket 전환 + 카피 트레이딩 기초
Phase 3 (신규): 내부자 탐지 + 본드 전략 + 정산 스캐너
Phase 4 (신규): 에어드롭 최적화 + 분쟁 트레이딩
Phase 5 (기존 Phase 4): 프로덕션 안정화 + 모니터링
```

---

## 4. 영상 기반 신규 전략 제안서

### 전략 A: 스마트 카피 트레이딩 시스템

**개요**: 고수익 트레이더를 자동으로 발견, 분석, 복제하는 엔드투엔드 시스템

**구성 요소**:
1. **트레이더 디스커버리 엔진**
   - HashDive API 연동으로 Sharpe Ratio > 1.0, Smart Score > 70 트레이더 자동 발견
   - 카테고리별 전문가 필터링 (정치, 스포츠, 크립토 등)
   - 보유 기간(hold time) 분석으로 장기/단기 트레이더 분류

2. **실시간 거래 감지**
   - WebSocket `last_trade_price` 구독
   - RPC 트랜잭션 디코딩으로 대상 지갑의 거래 식별
   - 펜딩 트랜잭션 모니터링으로 same-block 복제 시도

3. **자동 복제 실행**
   - Fill or Kill 주문으로 슬리피지 제한
   - 자동 TP/SL 설정 (기본: +30% TP, -20% SL)
   - 99센트 자동 리밋 셀 (가격 99센트 도달 시 자동 매도)

4. **성과 추적**
   - 트레이더별 복제 수익률 추적
   - 자동 언팔로우 (연속 손실 시)
   - 포트폴리오 리밸런싱

**예상 수익**: 주간 5-15% (영상 사례: 1주일 $50 → $103 = 106%)
**필요 인프라**: WebSocket 서버, Redis, 전용 Polygon 노드 (선택)

---

### 전략 B: 내부자 탐지 + 팔로우 시스템

**개요**: 이상 거래 패턴을 자동으로 탐지하고 내부자로 추정되는 지갑을 추적

**탐지 알고리즘**:
```python
def detect_insider(wallet_data):
    signals = []

    # Signal 1: 신규 지갑 + 단일 마켓 집중
    if wallet_data.age_days < 7 and wallet_data.unique_markets <= 2:
        signals.append("NEW_WALLET_FOCUSED")

    # Signal 2: 극저가 대량 매수
    if wallet_data.avg_entry_price < 0.15 and wallet_data.total_invested > 5000:
        signals.append("LOW_PRICE_HIGH_VOLUME")

    # Signal 3: 점진적 포지션 빌딩
    if wallet_data.trade_count > 5 and wallet_data.same_direction_pct > 0.9:
        signals.append("GRADUAL_BUILDING")

    # Signal 4: 과거 정확도
    if wallet_data.historical_accuracy > 0.8:
        signals.append("HIGH_ACCURACY_HISTORY")

    insider_score = len(signals) / 4.0
    return insider_score >= 0.5, signals
```

**데이터 소스**: Gamma API (지갑 포지션), Polygon Scan (온체인 거래 이력), HashDive (이상 거래 알림)

---

### 전략 C: 본드 + 에어드롭 복합 전략

**개요**: 본드 전략으로 안전한 수익을 확보하면서 동시에 에어드롭 자격을 위한 거래 볼륨을 축적

**실행 로직**:
1. 95%+ 확률 마켓 스캔 (Resolution Scanner 연동)
2. 마켓 규칙 자동 분석 (Claude API로 규칙 텍스트 해석)
3. 승인된 마켓에 자본 배분
4. 정산 대기 → $1 수령 → 다음 본드로 순환
5. 누적 볼륨 $50,000 달성까지 반복

**리스크 완화**:
- 단일 마켓 최대 투자: 잔고의 20%
- 규칙 해석 신뢰도 < 95% → 스킵
- 정산까지 남은 일수 > 60일 → 자금 회전 효율 저하로 스킵

---

### 전략 D: 정산/분쟁 모니터링 시스템

**개요**: UMA 오라클의 정산 제안 및 분쟁을 실시간 모니터링하여 마지막 수익 기회 포착

**파이프라인**:
```
UMA Oracle Contract → proposePrice TX 감지 →
정산 방향 확인 → 해당 마켓 가격 확인 →
가격 < 0.99 시 매수 → 2시간 분쟁 기간 대기 →
$1 정산 수령
```

**분쟁 발생 시**:
- 마켓 규칙 재분석 (Claude API)
- 분쟁 이력 기반 결과 예측
- 가격 변동에 따른 재매수/손절 판단

---

### 전략 E: 카운터 트레이딩 (역추적 전략)

**개요**: 지속적으로 손실을 내는 트레이더를 찾아 반대 포지션을 취하는 전략

**출처**: Polymarket_Insider_Exposed 영상에서 언급

**실행**:
1. 손실률 > 60% 트레이더 식별 (HashDive/Recon)
2. 해당 트레이더의 새 포지션 감지
3. 반대 방향으로 포지션 진입
4. 통계적 우위 확보 (60%+ 승률 기대)

**리스크**: 트레이더가 전략을 변경하거나 학습할 수 있음

---

## 5. 도구 및 플랫폼 요약

| 도구/플랫폼 | 목적 | URL / 접근 방법 | API 연동 가능 | PDR 포함 여부 | 비고 |
|------------|------|----------------|-------------|-------------|------|
| **HashDive** | 지갑 분석, Unusual Trades, Smart Score, Sharpe Ratio | hashdive.com | 가능 (추정) | 없음 | 가장 많이 언급된 분석 도구 |
| **Polybot** | 카피 트레이딩 (최고속 6초) | polybot.com (추정) | 가능 | 없음 | Ludicrous 모드, Discover 기능 |
| **PolyCop** | same-block 카피 트레이딩 | Telegram 봇 | Telegram API | 없음 | 자동 TP/SL, 리밋 오더 카피 |
| **Tradeox (Trade Fox)** | 카피 트레이딩 (8초) | tradeox.xyz (추정) | 가능 | 없음 | |
| **PolyQu** | 카피 트레이딩 (12초) | polyqu.com (추정) | 가능 | 없음 | |
| **Recon** | 지갑 분석, 트레이더 프로필 | recon.trade | 가능 (추정) | 없음 | |
| **Poly Tracker** | 마켓별 전문가 트레이더 탐지 | polytracker.com (추정) | 가능 (추정) | 없음 | 마켓 전문화 점수 |
| **Chainstack** | 전용 Polygon 노드 | chainstack.com | RPC/WebSocket | 없음 | ~$1,300/월 |
| **Bet More** | 본드 트레이딩 플랫폼 | betmore.io (추정) | 미확인 | 없음 | |
| **Claude Code (ClawdBot)** | AI 에이전트 자동화 | 로컬 실행 | Claude API/CLI | 부분적 (Type C) | Mac Mini 24/7 |
| **Polygon Scan** | 온체인 트랜잭션 분석 | polygonscan.com | API 가능 | 부분적 | |
| **Relay Link Bridge** | 자금 흐름 추적 | relay.link | 미확인 | 없음 | CEX → Polymarket 경로 추적 |
| **UMA Oracle** | 마켓 정산/분쟁 모니터링 | 스마트 컨트랙트 | 온체인 이벤트 | 없음 | proposePrice TX 모니터링 |
| **Gamma API** | Polymarket 마켓 메타데이터 | gamma-api.polymarket.com | REST API | 있음 | 현재 코드에서 사용 중 |
| **CLOB API** | 주문 실행, 가격 데이터 | clob.polymarket.com | REST/WS | 있음 | 현재 코드에서 사용 중 |

---

## 6. 리스크 업데이트: 영상에서 발견된 추가 리스크

### 6.1 기술적 리스크

| 리스크 | 설명 | 영향도 | 완화 방안 |
|--------|------|-------|----------|
| **프론트러닝 불가** | Admin-only 온체인 실행으로 전통적 프론트러닝 구조적 불가 | HIGH | 카피 트레이딩으로 전환, mempool 모니터링 활용 |
| **WebSocket 연결 불안정** | 장시간 구독 시 연결 끊김 | MEDIUM | 제로 다운타임 스위칭 (새 연결 수립 후 기존 연결 종료) |
| **슬리피지 리스크** | 카피 트레이딩 시 6-12초 지연으로 가격 변동 | HIGH | Fill or Kill 주문, 최대 슬리피지 한도 설정 |
| **노드 비용** | 전용 Polygon 노드 ~$1,300/월 | MEDIUM | 수익 대비 비용 분석, 공용 노드로 시작 |
| **API Rate Limit** | Gamma API, CLOB API 요청 제한 | MEDIUM | 캐싱 전략, 요청 배치 처리 |

### 6.2 시장 리스크

| 리스크 | 설명 | 영향도 | 완화 방안 |
|--------|------|-------|----------|
| **PvP 경쟁 심화** | Up/Down 마켓에서 봇 간 제로섬 경쟁 → 수익 감소 | HIGH | PvE 마켓 (이벤트 마켓)에 집중 |
| **규칙 해석 오류** | 본드 전략에서 마켓 규칙 오해 → 손실 | MEDIUM | Claude API로 규칙 이중 검증, 보수적 필터 |
| **분쟁 결과 뒤집힘** | 정산 방향이 분쟁으로 뒤집힐 가능성 | LOW | 소액 배팅, 분쟁 이력 분석 |
| **카피 대상 전략 변경** | 추적 중인 트레이더가 전략을 바꾸거나 손실로 전환 | MEDIUM | 다중 트레이더 추적, 자동 언팔로우 로직 |
| **유동성 부족** | 소규모 마켓에서 대량 주문 시 가격 영향 | MEDIUM | 주문 분할, 유동성 확인 후 진입 |

### 6.3 규제 리스크

| 리스크 | 설명 | 영향도 | 완화 방안 |
|--------|------|-------|----------|
| **내부자 거래 규제 변화** | 현재 규제 없으나 향후 도입 가능 | MEDIUM | 전략 다각화, 규제 모니터링 |
| **VPN 사용 제한** | 지역 제한 우회 시 계정 정지 가능 | HIGH | 규정 준수 확인, 법적 자문 |
| **에어드롭 규제** | 토큰 에어드롭이 증권으로 분류될 가능성 | LOW | 세금 전문가 상담 |

### 6.4 운영 리스크

| 리스크 | 설명 | 영향도 | 완화 방안 |
|--------|------|-------|----------|
| **24/7 가동 안정성** | Mac Mini/서버 다운타임 시 기회 상실 | MEDIUM | 자동 재시작, 모니터링 알림 |
| **복수 전략 충돌** | Type C와 카피 트레이딩이 동일 마켓에서 반대 신호 | LOW | 전략 우선순위 매트릭스, 충돌 해결 로직 |
| **자금 분산 비효율** | 5개 이상 전략에 자본 분산 → 개별 수익 감소 | MEDIUM | 전략별 자본 배분 최적화, 단계적 전략 추가 |

---

## 부록: 현재 소스 코드 vs. PDR vs. 영상 — 삼중 갭 분석

### 현재 구현 상태 (소스 코드 10개 파일)

| 파일 | PDR 대비 | 영상 대비 | 주요 갭 |
|------|---------|---------|--------|
| `scanner.py` (788줄) | Type C만 활성 (Type A 미사용) | 단일 전략 루프 | 멀티 전략 오케스트레이션 필요 |
| `market_data.py` (193줄) | REST만 구현 (WebSocket 미구현) | 실시간 데이터 없음 | WebSocket 전환 시급 |
| `trader.py` (382줄) | 기본 실행 구현 | 카피 트레이딩 미지원 | Fill or Kill, 자동 TP/SL 추가 |
| `type_a_detector.py` (61줄) | 구현됨 (미사용) | 영상에서 거의 언급 없음 | 실제 수익성 검증 필요 |
| `type_c_analyzer.py` (193줄) | Claude CLI 사용 (API 아님) | 에이전트 수준 미달 | API 전환, 에이전트 아키텍처 |
| `risk_manager.py` (188줄) | 기본 게이트 구현 | 카피 트레이딩/본드 리스크 없음 | 전략별 리스크 파라미터 추가 |
| `position_store.py` (321줄) | SQLite 구현 | 트레이더 추적 데이터 없음 | 지갑/트레이더 테이블 추가 |
| `discord_reporter.py` (151줄) | 기본 알림 구현 | 이상 거래 알림 없음 | 알림 유형 확장 |
| `dashboard.py` (785줄) | Flask 대시보드 구현 | 카피 트레이딩 모니터링 없음 | 전략별 뷰 추가 |
| `__init__.py` | 패키지 초기화 | - | - |

### 핵심 구현 우선순위 (종합)

```
P0 (즉시): WebSocket 전환 — REST 30초 폴링을 WebSocket 이벤트 드리븐으로
P0 (즉시): 카피 트레이딩 기초 모듈 — 지갑 추적 + 자동 복제
P1 (1주): 내부자 탐지 알고리즘 — 이상 거래 패턴 감지
P1 (1주): 본드 전략 모듈 — 95%+ 확률 마켓 자동 스캔/매수
P2 (2주): Resolution Scanner — UMA 오라클 모니터링
P2 (2주): 에어드롭 볼륨 트래커 — 누적 거래량 모니터링
P3 (4주): 분쟁 트레이딩 — 분쟁 이벤트 감지 + 규칙 분석
P3 (4주): Up/Down 봇 — 가격 오라클 연동 (PvP 리스크 평가 후)
```

---

*이 보고서는 23개 유튜브 영상 번역본, PDR 문서, 10개 소스 코드 파일을 기반으로 작성되었습니다.*
*분석 일자: 2026-03-21*
