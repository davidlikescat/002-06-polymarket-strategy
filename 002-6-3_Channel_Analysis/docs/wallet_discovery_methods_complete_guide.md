# Polymarket Copy Trading: 좋은 지갑을 찾는 세상의 모든 방법

> 작성일: 2026-03-21
> 관점: 전세계 상위 1% Copy Trading 전문 Researcher
> 소스: 웹 리서치 12회 + Kevin Callens 23개 영상 + 170+ 생태계 도구 분석

---

## 목차

1. [방법론 개요 & 분류 체계](#1-방법론-개요--분류-체계)
2. [Category A: 리더보드 & 공식 데이터](#2-category-a-리더보드--공식-데이터)
3. [Category B: 전문 분석 플랫폼 (무료)](#3-category-b-전문-분석-플랫폼-무료)
4. [Category C: 전문 분석 플랫폼 (유료)](#4-category-c-전문-분석-플랫폼-유료)
5. [Category D: 온체인 포렌식 (수동 분석)](#5-category-d-온체인-포렌식-수동-분석)
6. [Category E: API 기반 프로그래매틱 방법](#6-category-e-api-기반-프로그래매틱-방법)
7. [Category F: 오픈소스 도구 & 봇](#7-category-f-오픈소스-도구--봇)
8. [Category G: 소셜 미디어 & 커뮤니티 인텔리전스](#8-category-g-소셜-미디어--커뮤니티-인텔리전스)
9. [Category H: 고래 추적 & 이상거래 탐지](#9-category-h-고래-추적--이상거래-탐지)
10. [Category I: 지갑 바스켓 & 포트폴리오 전략](#10-category-i-지갑-바스켓--포트폴리오-전략)
11. [Category J: 크로스 플랫폼 분석](#11-category-j-크로스-플랫폼-분석)
12. [지갑 선별 기준 (10대 규칙)](#12-지갑-선별-기준-10대-규칙)
13. [반드시 피해야 할 함정 (Red Flags)](#13-반드시-피해야-할-함정-red-flags)
14. [Copy Trading 봇 비교](#14-copy-trading-봇-비교)
15. [$75 예산 실전 적용 플레이북](#15-75-예산-실전-적용-플레이북)
16. [전체 도구 디렉토리 (50+)](#16-전체-도구-디렉토리-50)

---

## 1. 방법론 개요 & 분류 체계

좋은 지갑을 찾는 방법은 크게 **10개 카테고리**로 분류된다:

```
┌─────────────────────────────────────────────────────────────┐
│                  지갑 발견 방법론 10대 분류                      │
├─────────────────────────────────────────────────────────────┤
│ A. 리더보드 & 공식 데이터     ← 가장 쉬움, 진입점               │
│ B. 무료 분석 플랫폼          ← 핵심 도구, 즉시 사용 가능         │
│ C. 유료 분석 플랫폼          ← 고급 필터, AI 인사이트            │
│ D. 온체인 포렌식 (수동)      ← 가장 깊은 분석, 전문가 영역       │
│ E. API 프로그래매틱          ← 자동화, 커스텀 지표               │
│ F. 오픈소스 도구             ← 무료, 커스터마이징 가능            │
│ G. 소셜/커뮤니티 인텔리전스   ← 실시간 알파, 집단 지성            │
│ H. 고래/이상거래 탐지        ← 내부자 포착, 빠른 대응            │
│ I. 지갑 바스켓 전략          ← 분산투자, 리스크 관리             │
│ J. 크로스 플랫폼 분석        ← 차익거래, 멀티소스 검증           │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Category A: 리더보드 & 공식 데이터

### 방법 A-1: Polymarket 공식 리더보드
- **URL**: https://polymarket.com/leaderboard
- **메커니즘**: PnL, Volume 기준 상위 트레이더 순위
- **필터**: Day / Week / Month / All-time
- **비용**: 무료
- **장점**: 가장 접근하기 쉬움
- **한계**: 봇과 인간 구분 불가, Sharpe Ratio 미제공

### 방법 A-2: Polymarket CLI 리더보드
- **URL**: https://github.com/Polymarket/polymarket-cli
- **메커니즘**: 터미널에서 직접 리더보드 쿼리
- **명령어**: `polymarket data leaderboard --period month --order-by pnl --limit 10`
- **비용**: 무료 (오픈소스)
- **장점**: 스크립트와 연동 가능

### 방법 A-3: Polymarket Data API 직접 호출
- **URL**: https://docs.polymarket.com/api-reference/introduction
- **메커니즘**: `/leaderboard` 엔드포인트로 프로그래매틱 접근
- **비용**: 무료 (인증 불필요)
- **장점**: 자동화 파이프라인 구축 가능

### 방법 A-4: Apify 리더보드 스크래퍼
- **URL**: https://apify.com/saswave/polymarket-leaderboard-scraper
- **메커니즘**: 코드 없이 리더보드 데이터 추출
- **비용**: Apify Free tier 제공
- **장점**: 비개발자도 사용 가능, JSON/CSV 출력

---

## 3. Category B: 전문 분석 플랫폼 (무료)

### 방법 B-1: HashDive
- **URL**: https://www.hashdive.com/
- **핵심 기능**:
  - **Smart Score** (-100 ~ 100): 성과, 오픈 포지션, 일관성 기반 종합 점수
  - **Unusual Trades**: 신규 지갑의 이상 거래 탐지 (Beta Insider Finder)
  - **Sharpe Ratio**: 리스크 대비 수익률 (1+ 양호, 1.5+ 우수)
  - **ROI 분포 차트**: 수익/손실 구간별 분포
  - **카테고리 필터**: 트레이더가 거래하는 분야별 분리
- **사용법**: Analysis → 지갑 주소 붙여넣기 → 분석 결과 확인
- **비용**: 무료 (Basic), 유료 (Standard/Premium)
- **평가**: ★★★★★ 가장 필수적인 도구

### 방법 B-2: Recon (recon.trade)
- **URL**: https://recon.trade
- **핵심 기능**:
  - **태그 시스템**: "Single Focus", "Multi-Topic" 등 자동 분류
  - **Hold Time 분석**: 보유 시간 (4시간+ = Copy Trading 적합)
  - **거래 스타일 프로파일링**: 봇 vs 인간, 스윙 vs 스나이퍼
- **사용법**: URL에 지갑 주소 직접 입력
- **비용**: 무료
- **평가**: ★★★★☆ Hold Time 데이터가 핵심 차별점

### 방법 B-3: PolymarketScan
- **URL**: https://polymarketscan.org/
- **핵심 기능**:
  - **45개 세부 필터**: PnL, ROI, Win Rate, Market Focus, Hold Time, Conviction
  - 정확한 All-time PnL
  - 포지션 히스토리
- **비용**: 무료
- **평가**: ★★★★☆ 가장 세밀한 필터링

### 방법 B-4: Polymarket Analytics
- **URL**: https://polymarketanalytics.com/traders
- **핵심 기능**:
  - 트레이더 리더보드 (PnL, Positions, Wins, Losses)
  - 입출금 추적으로 내부자 움직임 감지
  - 포트폴리오 분석
- **비용**: 무료
- **평가**: ★★★★☆

### 방법 B-5: Polyscan
- **URL**: https://app.polyscan.watch/
- **핵심 기능**:
  - 실시간 PnL 추적
  - 라이브 거래 피드
  - ASCII 차트 (CLI 버전)
- **비용**: 무료
- **평가**: ★★★☆☆

### 방법 B-6: PolyWallet
- **URL**: https://polymark.et/product/polywallet
- **핵심 기능**:
  - @핸들 또는 0x 주소로 검색
  - USDC 잔고, 포지션 가치, 실현 P&L
  - 리더보드 랭킹 표시
- **비용**: 무료
- **평가**: ★★★☆☆

### 방법 B-7: Polyguana
- **핵심 기능**: 독립 분석 플랫폼, 트레이더 리더보드
- **비용**: 무료

### 방법 B-8: PolyTrackHQ
- **핵심 기능**: 지갑 주소 붙여넣기 → 현재 포지션, 진입가, P&L, Win Rate, 거래 히스토리 즉시 확인
- **비용**: 무료

---

## 4. Category C: 전문 분석 플랫폼 (유료)

### 방법 C-1: Unusual Predictions (by Unusual Whales)
- **URL**: https://unusualwhales.com/predictions
- **핵심 기능**:
  - 주식시장 내부자 탐지로 유명한 Unusual Whales의 예측시장 확장판
  - **고래 추적 모듈**: 대형 트레이더 행동 분석 + 과거 성과 서피싱
  - **이상거래 탐지**: 잠재적 내부 정보 보유자 식별
  - 3백만+ X 팔로워 보유
- **비용**: 유료 (구독 기반)
- **평가**: ★★★★★ 주식시장 검증된 방법론의 예측시장 적용

### 방법 C-2: PolyIntel (Telegram Bot)
- **URL**: https://polymark.et/product/polyintel
- **핵심 기능**:
  - 10분마다 자동 알림
  - Top Insiders / Top Whales 분리 추적
  - 의심 거래 확률 분석
  - 포트폴리오 추적
- **비용**: 유료
- **평가**: ★★★★☆ 실시간 알림이 핵심

### 방법 C-3: PolyGains
- **URL**: https://polygains.com/
- **핵심 기능**:
  - 실시간 내부자 거래 탐지
  - 고래 알림
  - 고급 마켓 분석 터미널
  - CTF Exchange 컨트랙트 직접 모니터링
- **비용**: 유료
- **평가**: ★★★★☆

### 방법 C-4: Polywhaler
- **URL**: https://www.polywhaler.com/
- **핵심 기능**:
  - $10K+ 거래 실시간 추적
  - 추정 시장 영향도 표시
  - 지갑 프로파일링
  - 스마트 머니 행동 추적
- **비용**: 유료
- **평가**: ★★★★☆ #1 고래 추적기

### 방법 C-5: PolyVision (Telegram Bot)
- **핵심 기능**: Copy Trading 점수, P&L 분석, 리스크 메트릭, 레드 플래그 탐지
- **비용**: 유료

### 방법 C-6: PolyMonit
- **URL**: https://polymonit.com/
- **핵심 기능**: 실시간 지갑 추적, 고래 거래 발견, 저노이즈 알림
- **비용**: 유료

### 방법 C-7: Oddpool ("예측시장의 Bloomberg")
- **핵심 기능**: 크로스 플랫폼 데이터 집계, 라이브 확률, 스프레드, 유동성, 오더북 깊이, 차익거래 기회
- **비용**: 유료
- **평가**: ★★★★★ 기관급 데이터

### 방법 C-8: Poly Tracker (Kevin Callens 커스텀)
- **핵심 기능**:
  - 특정 마켓 내 모든 트레이더 추적 (예: 이스라엘-레바논 공습)
  - **Specialty(전문 분야) 분리**: 스포츠에서 손실이 있어도 특정 분야 승률만 추출
  - Consensus 테이블: 상위 트레이더들의 현재 포지션 합의
- **비용**: 커뮤니티 멤버십 (Financial Journey)
- **평가**: ★★★★★ 전문 분야 필터링이 혁신적

---

## 5. Category D: 온체인 포렌식 (수동 분석)

### 방법 D-1: PolygonScan 직접 분석
- **URL**: https://polygonscan.com/
- **메커니즘**:
  1. 지갑 주소 → PolygonScan에서 열기
  2. Token Transfers 탭 확인
  3. 자금 유입 경로 추적 (누가 보냈는지)
  4. USDC 유입량과 시점 분석
- **비용**: 무료
- **활용**: 내부자 확인 시 자금 출처 추적

### 방법 D-2: Relay Link Bridge 추적
- **메커니즘**:
  1. PolygonScan에서 "Relay Solver"로부터 자금 유입 확인
  2. Relay Link Bridge에서 TX 해시로 검색
  3. 원본 체인(BTC, SOL, ETH)의 발신 지갑 확인
  4. 발신 지갑의 다른 트랜잭션 추적
- **비용**: 무료
- **핵심**: 마두로 내부자는 이 방법으로 트럼프 행정부 연결 확인됨

### 방법 D-3: CEX 입출금 매칭
- **메커니즘**:
  1. 발신 지갑이 Coinbase에 자금 입금
  2. 동일 금액이 새 지갑으로 출금
  3. 새 지갑에서 Polymarket으로 이동
  4. 입금/출금 금액의 정확한 매칭으로 지갑 연결
- **비용**: 무료
- **예시**: 252 SOL → Coinbase 입금 → 동일 금액 새 지갑 출금 → Polymarket 자금화
- **한계**: 시간과 전문성 필요, Coinbase 이후 추적 불가

### 방법 D-4: 멀티 지갑 클러스터링
- **메커니즘**:
  1. 한 자금원에서 여러 Polymarket 지갑으로 자금 이동 패턴 발견
  2. 같은 시간대, 같은 마켓, 같은 방향의 거래 패턴
  3. 지갑 간 자금 흐름 그래프 작성
- **도구**: PolygonScan + 스프레드시트
- **비용**: 무료 (시간 투자 필요)

### 방법 D-5: Dune Analytics 커스텀 대시보드
- **URL**: https://dune.com/
- **관련 대시보드**:
  - https://dune.com/petertherock/polymarket-on-polygon (Polymarket on Polygon)
  - https://dune.com/filarm/polymarket-activity (Activity & Volume)
  - https://dune.com/seoul/poly (Address Tracker)
- **메커니즘**: SQL로 Polygon 블록체인 직접 쿼리하여 커스텀 분석
- **비용**: 무료 (기본), 유료 (고급)
- **예시 쿼리**: 특정 마켓에서 가장 많이 매수한 신규 지갑 Top 10

### 방법 D-6: Nansen Smart Money 라벨링
- **URL**: https://www.nansen.ai/
- **메커니즘**: 지갑에 "Smart Money", "Fund", "Whale" 등 라벨 부여
- **비용**: 유료 (월 $150+)
- **한계**: Polymarket 특화는 아니지만 Polygon 지갑 분석 가능

---

## 6. Category E: API 기반 프로그래매틱 방법

### 방법 E-1: Gamma API → 마켓 메타데이터
- **엔드포인트**: 마켓 목록, 인스트루먼트 정보
- **활용**: 어떤 마켓에 유동성이 높은지, 새 마켓 감지

### 방법 E-2: CLOB API → 오더북 & 거래 히스토리
- **엔드포인트**: 가격/거래 히스토리 타임시리즈, 오더북 스냅샷
- **활용**: 특정 마켓에서 대량 주문 탐지

### 방법 E-3: Data API → 유저 포지션 추적
- **엔드포인트**: 모든 유저의 오픈 포지션 (지갑 주소만 알면 됨)
- **인증**: 불필요 (공개 블록체인 데이터)
- **활용**: 특정 지갑의 현재 포지션과 P&L 실시간 추적

### 방법 E-4: WebSocket → 실시간 거래 스트림
- **메커니즘**: `last_trade_price` 이벤트 구독 → 모든 거래 실시간 수신
- **활용**: TX hash → RPC 디코딩 → maker/taker 지갑 추출

### 방법 E-5: 커스텀 스크리너 구축
```python
# 기본 구조
from py_clob_client import ClobClient

# 1. Data API로 리더보드 가져오기
leaderboard = client.get_leaderboard(period="month", limit=100)

# 2. 각 지갑의 포지션 분석
for trader in leaderboard:
    positions = client.get_positions(trader.wallet)
    # 승률, Sharpe Ratio, 전문 분야 계산

# 3. 기준에 맞는 지갑 필터링
# 4. WebSocket으로 실시간 추적 시작
```

### 방법 E-6: Polygon RPC 직접 모니터링
- **메커니즘**: Polygon 블록을 직접 구독하여 Polymarket CTF 컨트랙트의 모든 거래 캡처
- **도구**: QuickNode, Alchemy 등 RPC 제공자
- **비용**: QuickNode Free tier 사용 가능
- **장점**: 가장 빠른 거래 감지 (블록 레벨)

### 방법 E-7: Apify 스크래퍼 활용
- **URL**: https://apify.com/
- **도구들**:
  - Polymarket Leaderboard Scraper
  - Polymarket Markets Scraper
  - Polymarket Whales Tracker
- **비용**: Free tier 제공
- **장점**: 코드 없이 정기적 데이터 수집

---

## 7. Category F: 오픈소스 도구 & 봇

### 방법 F-1: polymarket-insider-detector
- **URL**: https://github.com/suislanchez/polymarket-insider-detector
- **기능**:
  - P-value 통계 분석
  - Pre-resolution 타이밍 분석
  - 고래 탐지
  - 지갑 클러스터링
- **언어**: Python
- **비용**: 무료

### 방법 F-2: polymarket-insider-tracker
- **URL**: https://github.com/pselamy/polymarket-insider-tracker
- **기능**:
  - 실시간 거래 모니터링
  - Fresh Wallet 탐지
  - Unusual Sizing 감지
  - Niche Market 진입 감지
- **언어**: Python
- **비용**: 무료

### 방법 F-3: Polymarket-Trading-Bot (53K+ lines)
- **URL**: https://github.com/dylanpersonguy/Polymarket-Trading-Bot
- **기능**:
  - 7가지 자동 전략 (차익거래, 수렴, 마켓메이킹, 모멘텀, AI 예측)
  - 고래 추적기 + Copy Trade 시뮬레이터
  - 실시간 대시보드
  - 병렬 마켓 스캐너
  - 페이퍼 트레이딩 모드
- **언어**: TypeScript
- **비용**: 무료

### 방법 F-4: Fully-Autonomous-Polymarket-AI-Trading-Bot
- **URL**: https://github.com/dylanpersonguy/Fully-Autonomous-Polymarket-AI-Trading-Bot
- **기능**:
  - 멀티 모델 앙상블 예측 (GPT-4o, Claude, Gemini)
  - 자동 리서치 엔진
  - 15+ 리스크 체크
  - 고래 추적
  - Fractional Kelly Sizing
  - 실시간 9탭 모니터링 대시보드
- **비용**: 무료

### 방법 F-5: PolyTerm (터미널 도구)
- **URL**: https://github.com/NYTEMODEONLY/polyterm
- **기능**:
  - 20+ 분석 기능
  - 고래 추적, 내부자 탐지 스코어링
  - 차익거래 스캔 (Kalshi 크로스 플랫폼 포함)
  - 워시 트레이드 탐지
  - UMA 분쟁 리스크 분석
  - 마켓 리스크 등급 (A-F)
  - 73+ 인터랙티브 TUI 스크린
- **비용**: 무료

### 방법 F-6: polymarket-tracker-bot (Discord)
- **URL**: https://github.com/Xyryllium/polymarket-tracker-bot
- **기능**: Discord에서 지갑 추적 + 자동 Copy Trading
- **비용**: 무료

### 방법 F-7: Awesome-Prediction-Market-Tools
- **URL**: https://github.com/aarora4/Awesome-Prediction-Market-Tools
- **기능**: 예측시장 도구 종합 디렉토리 (계속 업데이트)
- **비용**: 무료

### 방법 F-8: Awesome-Polymarket-Tools
- **URL**: https://github.com/harish-garg/Awesome-Polymarket-Tools
- **기능**: Polymarket 특화 도구/리소스 종합 목록
- **비용**: 무료

---

## 8. Category G: 소셜 미디어 & 커뮤니티 인텔리전스

### 방법 G-1: X (Twitter) 알파 추적
- **메커니즘**:
  - Polymarket 관련 계정 팔로우 (@Polymarket, @hash_dive, 트레이더 계정들)
  - "Polymarket insider" "fresh wallet" "whale" 키워드 검색
  - 자동 봇 계정 (@polytrackerbot) 팔로우: 스포츠 제외, 매수 포지션만 필터링
- **비용**: 무료
- **장점**: 가장 빠른 알파 소스 중 하나

### 방법 G-2: Discord 커뮤니티
- **Polymarket 공식**: http://polymarket.com/r/discord
- **Kevin Callens Financial Journey**: Insider Tracker + Resolution Scanner 접근
- **기타 트레이딩 커뮤니티**: 지갑 공유, 분석 토론
- **비용**: 무료 ~ 유료 (커뮤니티별 상이)
- **장점**: 실시간 정보 교환, 검증된 지갑 공유

### 방법 G-3: Telegram 그룹 & 봇
- **PolyIntel Bot**: 자동 내부자/고래 알림
- **PolyVision Bot**: Copy Trading 점수 제공
- **비용**: 다양
- **장점**: 모바일에서 실시간 알림

### 방법 G-4: YouTube & 블로그 분석
- **주요 채널**: Kevin Callens, 기타 Polymarket 트레이더
- **메커니즘**: 영상에서 공개되는 지갑 주소, 도구, 전략 수집
- **장점**: 무료 교육 + 실제 지갑 정보

### 방법 G-5: Medium 리서치 아티클
- **주요 저자**: @0xmega (Alex P.), @gemQueenx (Solana Levelup), @michalstefanow
- **핵심 글**:
  - "How To Find 100X Insider Polymarket Wallets To Copy"
  - "10 Main Rules CT Will Never Share With You"
  - "How To Find The BEST Polymarket Wallets Without Getting Rekt"
- **비용**: Medium Free tier 또는 $5/월

---

## 9. Category H: 고래 추적 & 이상거래 탐지

### 방법 H-1: 이상 거래 스캔 (HashDive Unusual Trades)
- **메커니즘**: 시간 범위 설정 (12h, 24h, 36h) → 가격순 정렬 → 비정상 대량 매수 식별
- **탐지 신호**:
  - Fresh Wallet (수일 내 생성) + 대규모 베팅
  - 단일 마켓에 $10K+ 집중 투입
  - 낮은 확률 마켓에 대량 매수

### 방법 H-2: 내부자 탐지 5대 신호 (Kevin Callens 방법론)
1. **Fresh Wallet**: 최근 생성된 지갑 + 첫 거래가 대규모
2. **저가 대량 매수**: 5~10센트 구간에서 수천 달러 투입
3. **점진적 포지션 빌딩**: 소액 시작 → 시간에 걸쳐 규모 증가 (기존 스캐너가 놓침)
4. **동일 카테고리 반복 승리**: 같은 분야에서 지속적 성공
5. **멀티 지갑 사용**: 하나의 자금원에서 여러 지갑으로 분산

### 방법 H-3: Polywhaler 실시간 고래 모니터링
- $10K+ 거래 실시간 추적
- 시장 영향도 추정치 제공
- 스마트 머니 행동 패턴 프로파일링

### 방법 H-4: Unusual Whales Anomaly Detector
- 주식시장 내부자 탐지 경험을 예측시장에 적용
- 트레이더 수익성, 과거 기록, 베팅 타이밍 종합 분석
- 대형 트레이더 과거 성과 서피싱

### 방법 H-5: 봇 내장 내부자 감지 (Kevin의 Insider Tracker)
- **메커니즘**:
  - Polymarket WebSocket에서 실시간 매수 주문 수신
  - 각 계정이 특정 마켓에서 얼마나 매수/매도했는지 누적 추적
  - 계정 나이 파악 → 잠재적 내부자 여부 판별
  - 다른 스캐너가 놓치는 **점진적 매수 패턴까지 감지**
- **차별점**: 단일 거래가 아닌 누적 포지션 빌딩을 추적

---

## 10. Category I: 지갑 바스켓 & 포트폴리오 전략

### 방법 I-1: 토픽 기반 지갑 바스켓
- **메커니즘**:
  1. 특정 주제 (지정학, 크립토, 문화 등)에서 상위 지갑 5~10개 선별
  2. 바스켓 내 80%+ 지갑이 같은 방향으로 진입할 때만 거래
  3. 가격 밴드 내에서 매수 확인
  4. 마켓 스프레드가 유리할 때만 실행
- **장점**: 단일 트레이더 의존 리스크 제거
- **출처**: 1.3M 지갑 분석 결과 기반

### 방법 I-2: 3-5-1 포트폴리오 배분법
```
┌────────────────────────────────────────────┐
│         3-5-1 Copy Trading 포트폴리오        │
├────────────────────────────────────────────┤
│ 50% → Grinder 지갑 (3~5개)                  │
│   • 꾸준한 수익, 높은 승률                    │
│   • 거래당 예산의 50%로 복제                   │
│                                            │
│ 30% → Specialist 지갑 (2~3개)               │
│   • 특정 분야 전문가                          │
│   • 전문 분야 거래만 복제                      │
│                                            │
│ 20% → Whale 지갑 (1~2개)                    │
│   • 대규모 수익 잠재력                        │
│   • 축소된 사이즈로 복제                       │
└────────────────────────────────────────────┘
```

### 방법 I-3: 전문 분야(Specialty) 분리 전략
- **메커니즘**: Kevin의 Poly Tracker처럼 트레이더의 전문 분야만 추출
- **예시**: 스포츠에서 손실을 봐도 이스라엘 공습 마켓에서 9승 0패인 지갑 → 해당 마켓 거래만 복제
- **핵심**: 전체 PnL이 마이너스여도 특정 분야에서 100% 승률인 지갑은 가치있음

### 방법 I-4: 최대 지갑 수 제한
- **규칙**: 6~10개 지갑 최대
- **이유**: 30+ 지갑 팔로우 시 상충 포지션 발생 (YES/NO 동시 보유)
- **결과**: 거래가 서로 상쇄되어 순수익 0에 수렴

---

## 11. Category J: 크로스 플랫폼 분석

### 방법 J-1: Polymarket vs Kalshi 크로스 체크
- **도구**: PolyTerm (내장 크로스 플랫폼 차익거래 스캔)
- **메커니즘**: 같은 이벤트의 가격 차이 발견 → 양쪽에서 역방향 베팅
- **활용**: Kalshi에서 강한 트레이더의 방향을 Polymarket에서 확인

### 방법 J-2: 뉴스 소스 크로스 레퍼런스
- **도구**: Grok AI, 뉴스 검색
- **메커니즘**: 분쟁(Dispute) 발생 시 규칙과 실제 사실 대조
- **예시**: 엡스타인 파일 마켓에서 규칙 분석 → 40센트에 매수 → 90센트에 매도 (100%+ 수익)

### 방법 J-3: 예측시장 디렉토리 활용
- **pm.wiki**: 350+ 예측시장 프로젝트 프로필
- **polymark.et**: Polymarket 도구 종합 디렉토리
- **defiprime.com**: 170+ 생태계 도구 가이드
- **활용**: 새로운 도구/방법 지속적 발견

---

## 12. 지갑 선별 기준 (10대 규칙)

### 필수 통과 기준

| # | 기준 | 최소값 | 이상적 값 |
|---|------|--------|-----------|
| 1 | **Win Rate** | 60%+ | 70%+ |
| 2 | **Sharpe Ratio** | 1.0+ | 2.0+ (3.0+ = 최고) |
| 3 | **Smart Score** (HashDive) | 상위 10% | 상위 3% |
| 4 | **Hold Time** | 4시간+ | 12시간+ |
| 5 | **거래 이력 기간** | 4개월+ | 6개월+ |
| 6 | **월간 거래 수** | < 100건 | 20~50건 |
| 7 | **수익률** | 2%+ (거래당) | 10~30% 대역 집중 |
| 8 | **Gain/Loss Ratio** | 2.0+ | 3.0+ |
| 9 | **유동성 마켓 거래** | 대부분 | 거의 전부 |
| 10 | **카테고리 집중도** | 2~3개 분야 | Single Focus |

### 가산점 기준

| 기준 | 설명 |
|------|------|
| ROI 분포 우편향 | 대부분 수익이 10~30% 구간에 집중 |
| 손절 패턴 | 40% 손실 수준에서 빠르게 끊음 (전체 손실 전 탈출) |
| 일관된 성장 곡선 | P&L 차트가 우상향 (급등급락 없이) |
| Recon "Single Focus" 태그 | 한 분야에만 집중 |

---

## 13. 반드시 피해야 할 함정 (Red Flags)

### 🚫 절대 복제 금지 지갑 유형

#### Red Flag 1: 봇 트레이더
- **특징**: BTC/ETH/SOL 15분 마켓에서 초고빈도 거래
- **위험**: 스프레드 차익으로 수익 → 복제 시 시장가로 매수하게 되어 엣지 상실
- **식별**: Hold Time 극히 짧음, 거래 수 비정상적으로 많음

#### Red Flag 2: 일회성 내부자
- **특징**: "Google", "OpenAI", "Times" 같은 이름, 1~2건만 베팅
- **위험**: 이미 여러 사람이 복제 → 엣지 소멸
- **식별**: 거래 수 극소, 특이한 닉네임

#### Red Flag 3: 다중 주제 올라운더
- **특징**: 정치, 크립토, 스포츠 동시에 높은 수익
- **위험**: 봇이거나 통계적 이상치일 가능성 높음
- **식별**: 카테고리 분산이 너무 넓음

#### Red Flag 4: 저유동성 마켓 전문가
- **특징**: "exotic" 이벤트에서만 거래
- **위험**: 복제 시 당신이 "exit liquidity"가 됨 (상대방의 매도를 위한 매수자)
- **식별**: 거래 마켓의 유동성 확인

#### Red Flag 5: 워시 트레이딩 (15% 의심)
- **특징**: 인상적인 거래 기록이 사실 자가매매
- **위험**: 실제로는 수익이 아닌 허위 기록
- **식별**: 약 15%의 Polymarket 지갑이 워시 트레이딩 의심

#### Red Flag 6: Copy Trader 베이팅 (신종 사기)
- **특징**:
  1. 한 지갑에서 공개 트랙 레코드 구축
  2. 충분한 복제자 확보 후 → 다른 지갑으로 전환
  3. 새 지갑에서 반대 방향 베팅
  4. 복제자들이 손실을 보면 반대편에서 수익
- **위험**: 의도적 함정
- **식별**: 갑자기 트레이딩 스타일 변경, 자금 인출 후 재등장

#### Red Flag 7: Zero Drawdown (의심스러운 무손실)
- **특징**: 큰 PnL인데 드로다운이 거의 0
- **위험**: 현실적으로 불가능한 기록 → 조작 의심

#### Red Flag 8: 잭팟 지갑
- **특징**: 큰 PnL + 낮은 Win Rate (< 30%)
- **위험**: 한 번 대박 후 연패 사이클 → 전략 없음
- **식별**: Win Rate < 30%인데 총 PnL 높음

---

## 14. Copy Trading 봇 비교

| 봇 | 속도 | 수수료 | 플랫폼 | 핵심 특징 |
|-----|------|--------|--------|-----------|
| **PolyCop** | < 1초 (same-block) | 0.5% | Telegram | 가장 빠름, 가격 오프셋, 비수탁형 |
| **Polybot** | ~6초 | 다양 | Telegram | Kevin 추천, 252 사용자 |
| **Polygun** | 빠름 | 다양 | Web/Telegram | 스나이핑 정밀도 |
| **Ratio** | 중간 | 다양 | Mobile | 모바일 편의성 |
| **Polycool** | 중간 | 다양 | Web | 레이어드 기능 |
| **커스텀 봇** | 최고 (직접 최적화) | 0% | 자체 | 완전한 제어권 |

### 봇 선택 기준
- **순수 속도**: PolyCop
- **스나이핑 정밀도**: Polygun
- **모바일 편의**: Ratio
- **기능 다양성**: Polycool
- **완전한 제어**: 커스텀 봇 (QuickNode 가이드 참고)

---

## 15. $75 예산 실전 적용 플레이북

### Phase 1: 지갑 발견 (비용 $0, 시간 2~3시간)

```
Step 1: HashDive → Unusual Trades 스캔 (무료)
Step 2: PolymarketScan → 45개 필터로 후보 20개 추출 (무료)
Step 3: Recon → Hold Time + 태그 확인 (무료)
Step 4: 10대 규칙으로 필터링 → 최종 5~8개 지갑 선별
```

### Phase 2: 검증 (비용 $0, 시간 1~2시간)

```
Step 5: HashDive → Sharpe Ratio, Smart Score, ROI 분포 확인
Step 6: PolygonScan → 자금 출처 확인 (워시 트레이딩 체크)
Step 7: 3-5-1 포트폴리오 구성:
        - Grinder 3개 ($37.50 = $12.50/지갑)
        - Specialist 2개 ($22.50 = $11.25/지갑)
        - Whale 1개 ($15.00)
```

### Phase 3: 실행 (비용 $0~소액)

```
Step 8: PolyCop (0.5% 수수료) 또는 무료 오픈소스 봇 설정
Step 9: 첫 주는 Paper Trading으로 검증
Step 10: 실전 진입 → 거래당 최대 $5~10
```

### 예상 시나리오 ($75 기준)

| 시나리오 | 월 수익률 | 월 예상 수익 |
|---------|----------|------------|
| 보수적 | 10~15% | $7.50~$11.25 |
| 평균적 | 20~30% | $15.00~$22.50 |
| 공격적 | 50~100% | $37.50~$75.00 |

---

## 16. 전체 도구 디렉토리 (50+)

### 분석 플랫폼
| 도구 | URL | 비용 | 핵심 기능 |
|------|-----|------|-----------|
| HashDive | hashdive.com | 무료/유료 | Smart Score, Unusual Trades |
| Recon | recon.trade | 무료 | Hold Time, 태그 |
| PolymarketScan | polymarketscan.org | 무료 | 45개 필터 |
| Polymarket Analytics | polymarketanalytics.com | 무료 | 트레이더 리더보드 |
| Polyscan | app.polyscan.watch | 무료 | 실시간 PnL |
| PolyWallet | polymark.et | 무료 | 지갑 분석 |
| Polyguana | - | 무료 | 리더보드 |
| PolyTrackHQ | - | 무료 | 즉시 포지션 확인 |

### 고래/내부자 추적
| 도구 | URL | 비용 | 핵심 기능 |
|------|-----|------|-----------|
| Unusual Predictions | unusualwhales.com/predictions | 유료 | 주식시장 검증 방법론 |
| Polywhaler | polywhaler.com | 유료 | $10K+ 추적 |
| PolyGains | polygains.com | 유료 | 내부자 탐지 터미널 |
| PolyIntel | Telegram | 유료 | 10분 자동 알림 |
| PolyInsider | polymark.et | 유료 | 고래 거래 대시보드 |
| PolyMonit | polymonit.com | 유료 | 저노이즈 알림 |
| Poly Tracker | 커뮤니티 | 유료 | 전문분야 필터링 |

### Copy Trading 봇
| 도구 | 플랫폼 | 비용 | 속도 |
|------|--------|------|------|
| PolyCop | Telegram | 0.5% | < 1초 |
| Polybot | Telegram | 다양 | ~6초 |
| Polygun | Web/Telegram | 다양 | 빠름 |
| Ratio | Mobile | 다양 | 중간 |
| Polycool | Web | 다양 | 중간 |

### 온체인 분석
| 도구 | URL | 비용 | 핵심 기능 |
|------|-----|------|-----------|
| PolygonScan | polygonscan.com | 무료 | 트랜잭션 추적 |
| Relay Link Bridge | relay.link | 무료 | 크로스체인 추적 |
| Dune Analytics | dune.com | 무료/유료 | SQL 커스텀 분석 |
| Nansen | nansen.ai | $150+/월 | Smart Money 라벨 |

### 오픈소스 도구
| 도구 | GitHub | 핵심 기능 |
|------|--------|-----------|
| insider-detector | suislanchez | P-value, 클러스터링 |
| insider-tracker | pselamy | 실시간 Fresh Wallet |
| Trading-Bot (53K lines) | dylanpersonguy | 7가지 전략 + 고래 추적 |
| AI-Trading-Bot | dylanpersonguy | 멀티 AI 앙상블 |
| PolyTerm | NYTEMODEONLY | 73+ TUI 스크린 |
| tracker-bot (Discord) | Xyryllium | Discord Copy Trading |
| py-clob-client | Polymarket | 공식 Python SDK |
| polymarket-cli | Polymarket | 공식 CLI |

### 디렉토리 & 리소스
| 리소스 | URL | 설명 |
|--------|-----|------|
| Awesome-Prediction-Market-Tools | GitHub (aarora4) | 예측시장 종합 디렉토리 |
| Awesome-Polymarket-Tools | GitHub (harish-garg) | Polymarket 특화 디렉토리 |
| polymark.et | polymark.et | 도구 디렉토리 |
| pm.wiki | pm.wiki | 350+ 프로젝트 프로필 |
| defiprime Guide | defiprime.com | 170+ 생태계 가이드 |
| Polymarket Docs | docs.polymarket.com | 공식 API 문서 |

---

## 핵심 결론

> **지갑 발견은 "도구"가 아니라 "파이프라인"이다.**

```
[무료 분석 플랫폼으로 후보 발굴]
         ↓
[10대 규칙으로 필터링]
         ↓
[온체인 포렌식으로 검증]
         ↓
[3-5-1 포트폴리오 구성]
         ↓
[Copy Trading 봇으로 자동 실행]
         ↓
[주간 리밸런싱 & 새 지갑 발굴]
```

**$75 예산으로 시작 가능하며, 모든 지갑 발견 도구는 무료로 사용 가능하다.**
**유일한 비용은 Copy Trading 봇 수수료 (0.5%)뿐이다.**

---

## 부록: 추가 발견 도구 (백그라운드 리서치)

### 추가 Copy Trading 봇
| 봇 | 비용 | 특징 |
|-----|------|------|
| **Polycool** (polycool.live) | 1%/거래 | 모바일 퍼스트, "상위 0.5% 지갑 거래", 비수탁형 |
| **Polymarket Bros** (brosonpm.trade) | 무료 | $4,000+ 거래만 모니터링 |
| **Polycopy** | 무료 | Telegram 봇, 기본 복제 |
| **Stand** (stand.trade) | 구독 | "lightning fast alerts" |

### 추가 분석 도구
| 도구 | 비용 | 특징 |
|------|------|------|
| **PolyVision** (polyvisionx.com) | 유료 | 10점 스코어링 알고리즘 (Sharpe Ratio 포함), redeem 포함 P&L 계산 |
| **PredictFolio** | 무료 | 종합 분석 |
| **Predicts.guru** | 무료 | 종합 분석 |
| **FirePolymarket** | 무료 | Smart vs Whale 분류 |
| **Tremor** | 유료 | SQL 분석 터미널 |
| **Polylerts** | 무료 (15지갑) | 최대 15개 지갑 무료 추적 |

### 추가 크로스 플랫폼 도구
| 도구 | 비용 | 특징 |
|------|------|------|
| **EventArb** | 무료 | 크로스 플랫폼 계산기 (Polymarket/Kalshi/Robinhood/IBKR) |
| **Prediction Hunt** | 무료 | 크로스 거래소 비교 |
| **Arkham Intelligence** | 무료/유료 | 블록체인 인텔리전스 (지갑 라벨링) |

### 핵심 API 디테일
- **리더보드 마이닝**: 10 카테고리 × 4 기간 × 2 정렬 = **80개 고유 조합** → 5,000~15,000개 지갑 추출 가능
- **WebSocket**: `real-time-data-client` 패키지로 sub-second 거래 감지, 각 메시지에 `proxyWallet`, `price`, `size`, `side`, `transactionHash` 포함
- **CTF Exchange 컨트랙트**: `0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E`
- **Polymarket 공식 AI Agent Repo**: 2,600+ GitHub stars

### 최종 통계
- **총 발견 방법**: 10개 카테고리, **60+ 도구/접근법**
- **무료 도구**: 35+
- **유료 도구**: 25+
- **오픈소스**: 10+ GitHub repos
- **최고 리소스**: https://github.com/aarora4/Awesome-Prediction-Market-Tools (150+ 도구, 18개 카테고리, 2일 전 업데이트)
