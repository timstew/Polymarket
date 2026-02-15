from datetime import datetime
from typing import Optional

import pandas as pd

from src.api_client import PolymarketDataClient
from src.models import Position, PortfolioSummary, PriceUpdate, Trade


class PnLEngine:
    def __init__(self):
        self.positions: dict[str, Position] = {}
        self.trades: list[Trade] = []
        self.pnl_history: list[tuple[datetime, float]] = []
        self.last_trade_timestamp: int = 0
        self._seen_tx_hashes: set[str] = set()
        self._client = PolymarketDataClient()

    def load_positions(self, positions: list[Position]) -> None:
        self.positions = {p.asset: p for p in positions}

    def load_positions_from_raw(self, raw: list[dict]) -> None:
        positions = [self._client._parse_position(r) for r in raw]
        self.load_positions(positions)

    def load_trades_from_raw(self, raw: list[dict]) -> list[Trade]:
        parsed = [self._client._parse_trade(r) for r in raw]
        new_trades = [
            t for t in parsed
            if t.transaction_hash not in self._seen_tx_hashes
        ]
        for t in new_trades:
            if t.transaction_hash:
                self._seen_tx_hashes.add(t.transaction_hash)
        self.trades.extend(new_trades)
        if new_trades:
            max_ts = max(t.timestamp for t in new_trades)
            self.last_trade_timestamp = max(self.last_trade_timestamp, max_ts)
        return new_trades

    def apply_price_update(self, update: PriceUpdate) -> Optional[str]:
        position = self.positions.get(update.asset_id)
        if position is None:
            return None

        position.cur_price = update.price
        position.current_value = position.size * update.price
        position.cash_pnl = position.current_value - position.initial_value
        if position.initial_value > 0:
            position.percent_pnl = (position.cash_pnl / position.initial_value) * 100
        else:
            position.percent_pnl = 0.0
        position.last_updated = datetime.now()
        return position.condition_id

    def get_portfolio_summary(self) -> PortfolioSummary:
        positions = list(self.positions.values())
        total_invested = sum(p.initial_value for p in positions)
        total_current = sum(p.current_value for p in positions)
        total_unrealized = sum(p.cash_pnl for p in positions)
        total_realized = sum(p.realized_pnl for p in positions)
        total_pnl = total_unrealized + total_realized
        pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0.0

        return PortfolioSummary(
            total_invested=total_invested,
            total_current_value=total_current,
            total_unrealized_pnl=total_unrealized,
            total_realized_pnl=total_realized,
            total_pnl=total_pnl,
            total_pnl_percent=pct,
            num_positions=len(positions),
        )

    def snapshot_pnl(self) -> None:
        summary = self.get_portfolio_summary()
        self.pnl_history.append((datetime.now(), summary.total_pnl))

    def get_asset_ids(self) -> list[str]:
        return list(self.positions.keys())

    def get_positions_dataframe(self) -> pd.DataFrame:
        if not self.positions:
            return pd.DataFrame()

        rows = []
        for p in self.positions.values():
            slug = p.event_slug or p.slug
            url = f"https://polymarket.com/event/{slug}" if slug else ""
            rows.append(
                {
                    "Market": p.title,
                    "Outcome": p.outcome,
                    "Size": p.size,
                    "Avg Price": p.avg_price,
                    "Cur Price": p.cur_price,
                    "Value": p.current_value,
                    "Cost": p.initial_value,
                    "P&L": p.cash_pnl,
                    "P&L %": p.percent_pnl,
                    "Realized": p.realized_pnl,
                    "Link": url,
                }
            )
        return pd.DataFrame(rows)

    def get_trades_dataframe(self, limit: int = 50) -> pd.DataFrame:
        if not self.trades:
            return pd.DataFrame()

        sorted_trades = sorted(self.trades, key=lambda t: t.timestamp, reverse=True)
        trades = sorted_trades[:limit]
        rows = []
        for t in trades:
            slug = t.event_slug or t.slug
            url = f"https://polymarket.com/event/{slug}" if slug else ""
            rows.append(
                {
                    "Time": datetime.fromtimestamp(t.timestamp).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                    "Market": t.title,
                    "Side": t.side,
                    "Outcome": t.outcome,
                    "Size": t.size,
                    "Price": t.price,
                    "Link": url,
                }
            )
        return pd.DataFrame(rows)

    def get_pnl_chart_data(self) -> pd.DataFrame:
        if not self.pnl_history:
            return pd.DataFrame()
        return pd.DataFrame(self.pnl_history, columns=["time", "pnl"])
