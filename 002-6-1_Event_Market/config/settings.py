import os
import warnings
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent.parent / ".env")

# Polymarket
POLYGON_PRIVATE_KEY = os.getenv("POLYGON_PRIVATE_KEY", "")
POLYMARKET_WALLET_ADDRESS = os.getenv("POLYMARKET_WALLET_ADDRESS", "")
CHAIN_ID = 137

# Polymarket API
GAMMA_API_URL = "https://gamma-api.polymarket.com"
CLOB_API_URL = "https://clob.polymarket.com"

# Bot
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
try:
    INITIAL_BALANCE = float(os.getenv("INITIAL_BALANCE", "500"))
except (ValueError, TypeError):
    INITIAL_BALANCE = 500.0

# M4: Warn if private key is set but DRY_RUN is off
if not DRY_RUN and not POLYGON_PRIVATE_KEY:
    warnings.warn("DRY_RUN=false but POLYGON_PRIVATE_KEY is empty. Trades will fail.", stacklevel=1)
if POLYGON_PRIVATE_KEY and len(POLYGON_PRIVATE_KEY) < 64:
    warnings.warn("POLYGON_PRIVATE_KEY looks too short. Verify it's a valid hex key.", stacklevel=1)
SCAN_INTERVAL = 1800  # 30 minutes (AI 기회 스캔 — Claude CLI 비용 고려)
MONITOR_INTERVAL = 60  # 1 minute (포지션 가격 체크 — API 가격만 조회, 가벼움)
MARKET_CACHE_TTL = 300

# Risk Management
MAX_SINGLE_TRADE_PCT = 0.10  # 일반 트레이드 10% (~$15) — Quarter-Kelly 기준
MAX_SINGLE_TRADE_TYPE_C_PCT = 0.20  # 고확신(90+) 20% (~$30) — 확실할 때 집중 배팅
MAX_OPEN_POSITIONS_PCT = 1.00  # 포지션 제한 없음 (일일/주간 손실 한도로 보호)
MAX_POSITIONS_COUNT = 5  # 동시 포지션 5개 (집중 + 적정 분산)
DAILY_LOSS_LIMIT_PCT = -0.08  # 손절 1회에 바로 정지 안 되도록 여유 확보
WEEKLY_LOSS_LIMIT_PCT = -0.10
WEEKLY_HALT_HOURS = 48

# Exit Strategy (Hybrid: binary market optimized)
# 손절: 투자금의 50% 이상 손실 시 (가격이 진입가의 50% 이하로 하락)
STOP_LOSS_CAPITAL_PCT = 0.50
# ≤7일: 정산 홀드 (매도 안 함, $1 or $0 자동 정산)
# >7일: 확신도+5 도달 시 매도 (자금 회전, 약간의 추가 수익 캡처)
HOLD_TO_SETTLEMENT_DAYS = 7
CONFIDENCE_EXIT_BUFFER = 5  # 확신도에 +5 해서 매도 (85 → 0.90에 매도)
CONFIDENCE_EXIT_CAP = 0.95  # 매도 기준 최대 0.95 (마지막 5%는 리스크 대비 수익 나쁨)
# 스프레드 프리미엄: 체결률 확보용 (매수가에 +2¢)
FILL_PREMIUM = 0.02

# Type A (disabled - kept for reference)
TYPE_A_THRESHOLD = 0.98

# Type C - AI Directional Prediction
TYPE_C_MIN_CONFIDENCE = 75
TYPE_C_MIN_EDGE_PCT = 0.03  # 3%로 완화 (더 많은 기회 진입)
TYPE_C_MIN_VOLUME_24H = 3000
TYPE_C_MAX_HOURS_TO_RESOLUTION = 336

# Market Scan
MARKET_SCAN_LIMIT = 200
# 스포츠/이스포츠 마켓 제외 (event slug prefix 기준)
EXCLUDED_EVENT_PREFIXES = [
    "nba", "nfl", "nhl", "mlb", "mls", "cbb", "cfb",   # 미국 스포츠
    "epl", "bun", "liga", "serie", "ligue", "ucl", "lal",  # 축구
    "elc", "sea", "fl1", "erd", "spl", "csl", "mex",     # 축구 2·3부+기타리그
    "ufc",                                                # 격투기
    "lol", "cs2", "val", "dota", "rl",                   # 이스포츠
    "f1", "nascar", "atp", "wta",                        # 기타 스포츠
]
EXCLUDED_EVENT_KEYWORDS = [
    "premier-league", "bundesliga", "la-liga", "serie-a", "ligue-1",
    "pro-football", "pro-basketball", "pro-baseball", "pro-hockey",
]
TYPE_C_MAX_ANALYZE = 50  # Claude에 보낼 최대 마켓 수 (점수 상위, 웹검색 활용)

# Claude CLI
CLAUDE_CLI_TIMEOUT = 600  # 10 minutes - 웹검색 다수 사용 시 시간 필요
CLAUDE_MODEL = "sonnet"  # 가볍고 기회 발견율 높음, Opus는 코딩용으로 확보

# Discord
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")

# Paths
BASE_DIR = Path(__file__).parent.parent
DB_PATH = BASE_DIR / "data" / "bot.db"
LOG_DIR = BASE_DIR / "logs"
PROMPTS_DIR = Path(__file__).parent / "prompts"
