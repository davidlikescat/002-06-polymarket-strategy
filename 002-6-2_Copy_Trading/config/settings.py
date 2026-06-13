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
PRUNE_INACTIVE_HOURS = 72  # Remove wallets with no trades for this long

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
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "bot.db"
LOG_DIR = BASE_DIR / "logs"
WALLETS_JSON = BASE_DIR / "config" / "wallets.json"
