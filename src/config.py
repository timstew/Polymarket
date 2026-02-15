# API endpoints
DATA_API_BASE = "https://data-api.polymarket.com"
POSITIONS_ENDPOINT = f"{DATA_API_BASE}/positions"
TRADES_ENDPOINT = f"{DATA_API_BASE}/trades"
ACTIVITY_ENDPOINT = f"{DATA_API_BASE}/activity"
CLOSED_POSITIONS_ENDPOINT = f"{DATA_API_BASE}/closed-positions"

# WebSocket
CLOB_WSS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
RTDS_WSS_URL = "wss://ws-live-data.polymarket.com"

# Polling intervals
POSITION_POLL_INTERVAL_SEC = 30
TRADE_POLL_INTERVAL_SEC = 5
AUTOREFRESH_INTERVAL_MS = 5000

# API limits
DEFAULT_POSITION_LIMIT = 500
DEFAULT_TRADE_LIMIT = 100
POSITION_SIZE_THRESHOLD = 0.0
