from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Position:
    asset: str  # token_id
    condition_id: str
    outcome: str  # "Yes" or "No"
    size: float
    avg_price: float
    cur_price: float
    initial_value: float
    current_value: float
    cash_pnl: float
    percent_pnl: float
    realized_pnl: float
    title: str
    slug: str
    event_slug: str = ""
    end_date: Optional[str] = None
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class Trade:
    side: str  # "BUY" or "SELL"
    asset: str
    condition_id: str
    size: float
    price: float
    timestamp: int
    title: str
    outcome: str
    transaction_hash: str = ""
    slug: str = ""
    event_slug: str = ""


@dataclass
class PortfolioSummary:
    total_invested: float
    total_current_value: float
    total_unrealized_pnl: float
    total_realized_pnl: float
    total_pnl: float
    total_pnl_percent: float
    num_positions: int
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class PriceUpdate:
    asset_id: str
    price: float
    timestamp: str


@dataclass
class ActivityEvent:
    """An activity event from the RTDS WebSocket or /activity REST endpoint."""
    user: str
    proxy_wallet: str
    asset: str
    condition_id: str
    side: str
    size: float
    usdc_size: float
    price: float
    timestamp: int
    title: str
    outcome: str
    slug: str = ""
    event_slug: str = ""
    transaction_hash: str = ""
