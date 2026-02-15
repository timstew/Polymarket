from typing import Any, Optional

import requests

from src.config import (
    ACTIVITY_ENDPOINT,
    CLOSED_POSITIONS_ENDPOINT,
    DEFAULT_POSITION_LIMIT,
    DEFAULT_TRADE_LIMIT,
    POSITION_SIZE_THRESHOLD,
    POSITIONS_ENDPOINT,
    TRADES_ENDPOINT,
)
from src.models import ActivityEvent, Position, Trade


class PolymarketDataClient:
    def __init__(self, base_url: str | None = None):
        self.session = requests.Session()
        self._positions_url = POSITIONS_ENDPOINT
        self._trades_url = TRADES_ENDPOINT
        self._activity_url = ACTIVITY_ENDPOINT
        self._closed_url = CLOSED_POSITIONS_ENDPOINT

    def _get_json(self, url: str, **kwargs: Any) -> list[dict]:
        resp = self.session.get(url, **kwargs)
        resp.raise_for_status()
        return resp.json()

    def get_positions(
        self,
        user_address: str,
        limit: int = DEFAULT_POSITION_LIMIT,
        size_threshold: float = POSITION_SIZE_THRESHOLD,
    ) -> list[Position]:
        params = {
            "user": user_address,
            "limit": limit,
            "sizeThreshold": size_threshold,
        }
        raw = self._get_json(self._positions_url, params=params)
        return [self._parse_position(r) for r in raw]

    def get_trades(
        self,
        user_address: str,
        limit: int = DEFAULT_TRADE_LIMIT,
        after_timestamp: Optional[int] = None,
    ) -> list[Trade]:
        params: dict[str, Any] = {
            "user": user_address,
            "limit": limit,
        }
        if after_timestamp is not None:
            params["after"] = after_timestamp
        raw = self._get_json(self._trades_url, params=params)
        return [self._parse_trade(r) for r in raw]

    def get_closed_positions_pnl(self, user_address: str) -> float:
        """Fetch total realized P&L from closed/redeemed positions."""
        raw = self._get_json(self._closed_url, params={"user": user_address})
        return sum(float(r.get("realizedPnl", 0)) for r in raw)

    def get_activity(
        self,
        user_address: str,
        limit: int = 150,
    ) -> list[ActivityEvent]:
        params: dict[str, Any] = {
            "user": user_address,
            "limit": limit,
        }
        raw = self._get_json(self._activity_url, params=params)
        return [self._parse_activity(r) for r in raw]

    @staticmethod
    def _parse_activity(data: dict) -> ActivityEvent:
        return ActivityEvent(
            user=data.get("user", ""),
            proxy_wallet=data.get("proxyWallet", ""),
            asset=data.get("asset", ""),
            condition_id=data.get("conditionId", ""),
            side=data.get("side", ""),
            size=float(data.get("size", 0)),
            usdc_size=float(data.get("usdcSize", 0)),
            price=float(data.get("price", 0)),
            timestamp=int(data.get("timestamp", 0)),
            title=data.get("title", ""),
            outcome=data.get("outcome", ""),
            slug=data.get("slug", ""),
            event_slug=data.get("eventSlug", ""),
            transaction_hash=data.get("transactionHash", ""),
        )

    @staticmethod
    def _parse_position(data: dict) -> Position:
        return Position(
            asset=data["asset"],
            condition_id=data["conditionId"],
            outcome=data.get("outcome", ""),
            size=float(data.get("size", 0)),
            avg_price=float(data.get("avgPrice", 0)),
            cur_price=float(data.get("curPrice", 0)),
            initial_value=float(data.get("initialValue", 0)),
            current_value=float(data.get("currentValue", 0)),
            cash_pnl=float(data.get("cashPnl", 0)),
            percent_pnl=float(data.get("percentPnl", 0)),
            realized_pnl=float(data.get("realizedPnl", 0)),
            title=data.get("title", ""),
            slug=data.get("slug", ""),
            event_slug=data.get("eventSlug", ""),
            end_date=data.get("endDate"),
        )

    @staticmethod
    def _parse_trade(data: dict) -> Trade:
        return Trade(
            side=data.get("side", ""),
            asset=data.get("asset", ""),
            condition_id=data.get("conditionId", ""),
            size=float(data.get("size", 0)),
            price=float(data.get("price", 0)),
            timestamp=int(data.get("timestamp", 0)),
            title=data.get("title", ""),
            outcome=data.get("outcome", ""),
            transaction_hash=data.get("transactionHash", ""),
            slug=data.get("slug", ""),
            event_slug=data.get("eventSlug", ""),
        )
