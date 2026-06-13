# Polymarket 핵심 전략: Copy Trading & Insider Tracking

> 분석 일자: 2026-03-21
> 출처: Kevin Callens 채널 23개 영상 분석
> 관련 프로젝트: 002-6-1_Event_Market (PDR 보완용)

---

## 1. Copy Trading (카피 트레이딩)

### 1.1 핵심 개념

Polymarket은 **블록체인(Polygon)에서 운영**되므로 모든 거래가 공개된다.
수익성 높은 트레이더의 지갑 주소를 찾아 그 거래를 **자동으로 실시간 복제**하는 전략.

### 1.2 실제 수익 사례

| 사례 | 결과 |
|------|------|
| Kevin 커스텀 봇 (1주일) | $50 → $103 (106% 수익) |
| 커뮤니티 멤버 | 하루 $500+ 완전 자동 |
| Polybot 두 번째 지갑 | 27%, 36%, 90% 개별 거래 수익 |
| 커뮤니티 멤버 (대형) | 단일 거래 $375, $241 현금화 |

### 1.3 작동 구조

```
1. 수익성 트레이더 발견 (HashDive, Poly Tracker)
     ↓
2. 지갑 주소 확보 + 분석 (Sharpe Ratio, Smart Score)
     ↓
3. Copy Trading 봇에 등록 (Polybot, PolyCop, Tradeox)
     ↓
4. WebSocket으로 실시간 거래 감지
     ↓
5. same-block(2초) ~ 6초 내 자동 복제 실행
     ↓
6. 자동 TP(익절) / SL(손절) 적용
```

### 1.4 기술적 핵심 (커스텀 봇 구조)

Kevin이 직접 만든 커스텀 봇의 아키텍처:

1. **Polymarket WebSocket** 구독 → `last_trade_price` 이벤트로 모든 거래 수신
2. 문제: WebSocket은 **maker/taker 지갑 정보를 제공하지 않음**
3. 해결: 이벤트에 포함된 **TX hash를 RPC로 디코딩** → maker/taker 지갑 추출
4. 추적 대상 지갑의 거래면 → **CLOB API로 즉시 동일 주문 실행**
5. 매수 후 **99센트에 자동 매도 지정가 주문** 설정

```
WebSocket event → TX hash 추출 → RPC decode →
maker/taker 식별 → 대상 지갑 매칭 →
CLOB API 주문 실행 → 99¢ limit sell 설정
```

**인프라 요구사항:**
- 전용 Polygon 노드 (Chainstack): ~$1,300/월
- Full 노드 (Archive 불필요), WebSocket + JSON RPC
- 초당 ~72건의 Polygon 트랜잭션 처리 필요

### 1.5 Copy Trading 봇 속도 비교

| 봇 | 속도 | 특징 |
|----|------|------|
| **커스텀 봇** | same-block (2초) | 전용 Polygon 노드 필요 (~$1,300/월) |
| **PolyCop** | same-block ~ 1블록 | 자동 TP/SL, Telegram 기반 |
| **Polybot** | 2블록 (4~6초) | Discover 기능, Ludicrous 모드 |
| **Tradeox** | ~8초 | 데스크톱 UI, Counter Trade 가능 |
| **PolyQu** | ~12초 | Telegram 기반, 모바일 친화적 |

### 1.6 좋은 Copy Trading 대상 선별 기준

| 지표 | 기준 | 도구 |
|------|------|------|
| **Sharpe Ratio** | 1+ (좋음), 2+ (매우 좋음), 3+ (탁월) | HashDive |
| **Smart Score** | 상위 3% 이상 | HashDive |
| **보유 시간 (Hold Time)** | 4시간+ (짧으면 봇이라 복제 불가) | Recon |
| **거래 카테고리 집중도** | 단일 카테고리 전문가 우대 | Poly Tracker |
| **승률 vs 수익** | P&L 높아도 승률 20%면 위험 → Sharpe 확인 | HashDive |
| **태그** | "Single Focus" = 한 분야 전문가 | Recon |

### 1.7 핵심 설정 파라미터

```
- 고정 금액: 거래당 $30~$100 (소액 테스트)
- 일일 한도: $100~$500
- 가격 범위: 5센트 ~ 95센트만 복제
- Slippage 제한: 5% (과도한 가격 매수 방지)
- 자동 TP: +30%
- 자동 SL: -20%
- 매도 복제: 선택적 (때로 역효과 — $560 손실 사례 있음)
- 최소 트리거: 대형 거래만 복제 옵션
- 99¢ 자동 limit sell: 정산 직전 자동 매도
```

### 1.8 Copy Trading 리스크

| 리스크 | 설명 | 완화 방안 |
|--------|------|----------|
| **슬리피지** | 인기 지갑일수록 동시 복제 → 가격 상승 | Slippage 5% 제한, Fill or Kill 주문 |
| **매도 복제 역효과** | 대상이 잘못된 매도 후 반대 베팅 | 매도 복제 비활성 + SL로 대체 |
| **전략 변경** | 대상 트레이더가 전략 변경/은퇴 | 다중 지갑 추적, 자동 언팔로우 |
| **속도 경쟁** | 느린 봇 사용 시 이미 가격 상승 후 매수 | 최고속 봇 사용 (PolyCop, Polybot) |
| **Counter Trading 위험** | 누군가 내 봇을 역이용 | 비공개 지갑 목록 운영 |

---

## 2. Insider Tracking (내부자 추적)

### 2.1 핵심 개념

Polymarket은 **주식시장과 달리 내부자 거래에 대한 법적 규제가 없음**.
블록체인 공개 데이터를 분석하여 내부 정보를 가진 것으로 추정되는 지갑을 찾아 추적하는 전략.

### 2.2 실제 내부자 사례

| 사례 | 수익 | 패턴 |
|------|------|------|
| **마두로(베네수엘라) 내부자** | $436,760 | 7~8센트에 대량 매수, 하루 만에 현금화. 트럼프 행정부 연결 확인 (STVLu 도메인) |
| **이스라엘 공습 내부자** | $32,600/월 | 같은 마켓 반복 베팅, 항상 적중. 수개월간 추적됨 |
| **Netflix 내부자** | $51,000/월 | Netflix 관련 마켓만 거래, 글로벌 1위 사전 예측 |
| **엡스타인 파일 내부자들** | $150,000+ | 파일 공개 직전 신규 지갑으로 대량 매수 |
| **트럼프 관세 내부자** | $500,000+ | 배런 트럼프 루머 (미확인) |

### 2.3 내부자 탐지 5대 시그널

```
Signal 1: Fresh Wallet (신규 지갑)
  → 생성 7일 이내 + 단일 마켓 집중
  → 예: 마두로 내부자 — 새 계정 개설 후 베네수엘라 마켓에만 투자

Signal 2: 극저가 대량 매수
  → 7~15센트 수준에서 $5,000+ 투입
  → 예: 마두로 내부자 — 7-8센트에 수만 달러 투입

Signal 3: 점진적 포지션 빌딩
  → 소액 시작 → 시간 경과 → 대량 매수
  → 예: 마두로 내부자 — 처음 $1,300 → 이후 $5,000, $6,000, $7,000 연속 매수
  → 기존 스캐너는 이 패턴을 놓침 (단일 대형 거래만 감지)

Signal 4: 동일 카테고리 반복 적중
  → 같은 마켓에서 연속 승리
  → 예: 이스라엘 공습 내부자 — 항상 같은 마켓에 베팅, 항상 적중

Signal 5: 다중 지갑 사용
  → 수익금으로 새 지갑 생성 → 추적 방해 시도
  → 예: 수익금 → Coinbase 입금 → 새 지갑으로 출금 → 새 Polymarket 계정
```

### 2.4 탐지 도구 체계

#### 1단계: 이상 거래 발견

| 도구 | 기능 | 비용 |
|------|------|------|
| **HashDive** (Unusual Trades) | 대량 이상 거래 자동 탐지, 가격순 정렬 | 무료 |
| **Insider Tracker** (Kevin 커스텀) | 점진적 포지션 빌딩 추적, 실시간 알림 | 유료 (커뮤니티) |
| **Poly Tracker** (Kevin 커스텀) | 마켓별 전문 트레이더 분리, 승률/P&L 추적 | 유료 (커뮤니티) |

**HashDive 사용법:**
```
Whales → Unusual Trades → 기간 설정 (36~72시간) →
가격순 정렬 → 저가 대량 매수 지갑 발견 →
지갑 주소 복사 → polymarket.com/profile/[주소]에서 확인
```

**Poly Tracker 핵심 기능:**
- 특정 마켓(예: 이스라엘 공습)의 모든 트레이더를 추적
- 트레이더의 **전문 분야(specialty)**를 분리하여 표시
- 스포츠 베팅에서 손실이 있어도 **특정 마켓에서의 승률만 추출** 가능
- 상위 트레이더의 현재 활성 포지션을 Consensus 테이블로 표시

#### 2단계: 온체인 분석 (지갑 출처 추적)

```
지갑 주소
  → Polygon Scan (토큰 전송 내역 확인)
    → Relay Link Bridge (브릿지 트랜잭션 추적)
      → 발신 지갑 확인
        → Coinbase 등 CEX 입출금 금액 매칭
          → 다중 지갑 연결 확인
```

**마두로 내부자 추적 사례 (전체 흐름):**
```
내부자 Polymarket 지갑
  → Relay Solver로 자금 수신 확인
    → Solana 지갑에서 전송
      → Coinbase에 252 SOL 입금
        → 같은 금액 새 지갑으로 출금
          → STVLu 도메인 발견
            → 트럼프 행정부 연결 확인
```

#### 3단계: 지갑 품질 분석

| 지표 | 확인 사항 | 도구 |
|------|----------|------|
| Sharpe Ratio | 위험 대비 수익률 | HashDive |
| Smart Score | 상위 몇 % 사용자인지 | HashDive |
| ROI 분포 | 10~30% 이익 집중 vs 올인 도박 | HashDive |
| 손실 패턴 | 40%에서 손절 vs 전액 손실 | HashDive |
| 카테고리 | 정치/스포츠/문화 등 전문 분야 | HashDive, Recon |
| 보유 시간 | 4시간+ 권장 | Recon |
| 태그 | "Single Focus" = 전문가 | Recon |

### 2.5 내부자 vs 일반 트레이더 구분

**내부자 가능성 높음:**
- Fresh Wallet + 단일 마켓 올인 + 극저가 매수
- 이벤트 발생 직전 대량 매수
- 수익 후 즉시 인출 → Coinbase로 이동
- 같은 마켓 반복 적중 (이스라엘 공습, Netflix 패턴)

**내부자 아닐 가능성:**
- 시장 심리에 따른 투자 (이란 긴장 고조 시기)
- Liquidity Rewards(연 4% APR) 목적의 장기 보유
- 다양한 마켓에 분산 투자
- 스포츠 베팅 혼재

---

## 3. 복합 전략: Insider Tracking → Copy Trading 파이프라인

### 3.1 전체 플로우

```
Phase 1: 내부자 발견
  HashDive Unusual Trades 모니터링
  + Insider Tracker 봇 (점진적 매수 감지)
  + Fresh Wallet 알림
     ↓
Phase 2: 지갑 검증
  Polygon Scan 온체인 분석
  + Relay Link Bridge 자금 추적
  + HashDive 수익률/Sharpe Ratio 분석
  + Recon 보유시간/태그 확인
     ↓
Phase 3: Copy Trading 설정
  검증된 지갑 → Polybot/PolyCop 등록
  + Slippage 5% 제한
  + 자동 TP +30% / SL -20%
  + 99¢ limit sell 설정
     ↓
Phase 4: 모니터링 & 관리
  Discord/Telegram 알림
  + 주간 수익률 리뷰
  + 성과 하락 시 자동 언팔로우
  + 신규 내부자 지속 탐색
```

### 3.2 002-6-1 PDR과의 연계 방안

현재 PDR은 **"비효율을 찾아라"** (Type A/B/C 아비트리지)에만 집중.
영상에서 가장 검증된 전략은 완전히 다른 패러다임:

| PDR 현재 전략 | 영상 핵심 전략 |
|--------------|---------------|
| 가격 비효율 탐지 (수동적) | **사람(내부자)을 찾고 따라가기 (능동적)** |
| Claude AI로 확률 분석 | **온체인 데이터로 지갑 행동 분석** |
| 30초~15분 주기 스캔 | **WebSocket 실시간 (2초 내 반응)** |
| 독립적 판단 | **검증된 트레이더의 판단을 차용** |

**통합 전략 제안:**
```
Type C (AI 분석) → 마켓 1차 필터링
  + Insider Tracking → 고확률 지갑 발견
    + Copy Trading → 자동 실행
```

세 전략은 상호 배타적이지 않으며, **Type C로 유망 마켓을 선별하고,
해당 마켓에서 내부자를 탐지하여, Copy Trading으로 자동 실행**하는
복합 파이프라인이 최적.

---

## 4. 도구 및 플랫폼 정리

| 도구 | 용도 | URL/접근 | 비용 |
|------|------|---------|------|
| **HashDive** | 지갑 분석, Unusual Trades, Smart Score, Sharpe Ratio | hashdive.com | 무료 |
| **Polybot** | Copy Trading (최고속 6초), Discover 기능 | Telegram 봇 | 무료 |
| **PolyCop** | same-block Copy Trading, 자동 TP/SL | Telegram 봇 | 무료 |
| **Tradeox** | Copy Trading (8초), Counter Trade, 데스크톱 UI | tradeox.xyz | 무료 |
| **PolyQu** | Copy Trading (12초), 모바일 Telegram | Telegram 봇 | 무료 |
| **Recon** | 지갑 태그, 보유시간, 트레이더 프로필 | recon.trade | 무료 |
| **Poly Tracker** | 마켓별 전문가 추적, 승률 분리 | Kevin 커스텀 | 유료 |
| **Insider Tracker** | 점진적 매수 탐지, 실시간 알림 | Kevin 커스텀 | 유료 |
| **Polygon Scan** | 온체인 트랜잭션 분석 | polygonscan.com | 무료 |
| **Relay Link Bridge** | 자금 출처 추적, 브릿지 트랜잭션 | relay.link | 무료 |
| **Chainstack** | 전용 Polygon 노드 (same-block 복제용) | chainstack.com | ~$1,300/월 |

---

## 5. 보너스: 분쟁(Dispute) 트레이딩

### 핵심 개념

마켓 정산 결과에 이의가 제기될 때, 규칙 해석의 차이로 가격이 급변하는 상황을 이용.

### 엡스타인 파일 사례

1. 마켓: "트럼프 행정부가 1월 6일에 엡스타인 파일을 공개할 것인가?"
2. 1월 6일에 공식 사이트에서 파일이 삭제 후 수정/재업로드됨 (1월 6일 타임스탬프)
3. 규칙: "재공개, 수정된 파일, 부분 공개 등 **모든 형태의 공개**가 해당"
4. 분쟁 발생 → 가격 급락 (패닉)
5. Kevin: Grok AI에 규칙 입력 → "Yes" 판정 확인 → 40%에서 매수 → 89-90%에서 매도
6. **15분 만에 100%+ 수익**
7. 커뮤니티 멤버: 정산까지 보유 → $6,000+ 현금화

### 분쟁 트레이딩 프로세스

```
1. 분쟁(Dispute) 발생 감지 (UMA Oracle 모니터링)
2. 마켓 규칙 정독
3. AI(Grok/Claude)에 규칙 + 상황 입력 → Yes/No 판정
4. 확신도 높으면 패닉 가격에 매수
5. 가격 회복 시 매도 or 정산까지 보유
```

---

*이 문서는 Kevin Callens 유튜브 채널 23개 영상의 한국어 번역 분석을 기반으로 작성되었습니다.*
*분석 일자: 2026-03-21*
