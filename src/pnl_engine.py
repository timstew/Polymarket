from collections import defaultdict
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
        self.closed_realized_pnl: float = 0.0
        self._baseline_pnl: Optional[PortfolioSummary] = None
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
        open_realized = sum(p.realized_pnl for p in positions)
        total_realized = open_realized + self.closed_realized_pnl
        total_pnl = total_unrealized + total_realized
        pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0.0

        return PortfolioSummary(
            total_invested=total_invested,
            total_current_value=total_current,
            total_unrealized_pnl=total_unrealized,
            total_realized_pnl=total_realized,
            total_pnl=total_pnl,
            total_pnl_percent=pct,
            num_positions=len({p.condition_id for p in positions}),
        )

    def capture_baseline(self) -> None:
        """Record the current P&L as the session baseline."""
        self._baseline_pnl = self.get_portfolio_summary()

    def get_session_deltas(self) -> dict[str, float]:
        """Return realized and total P&L change since session start.

        If no baseline captured yet, returns zeros.
        """
        if self._baseline_pnl is None:
            return {"realized_delta": 0.0, "total_delta": 0.0}

        current = self.get_portfolio_summary()
        return {
            "realized_delta": current.total_realized_pnl - self._baseline_pnl.total_realized_pnl,
            "total_delta": current.total_pnl - self._baseline_pnl.total_pnl,
        }

    def snapshot_pnl(self) -> None:
        summary = self.get_portfolio_summary()
        self.pnl_history.append((datetime.now(), summary.total_pnl))

    def get_asset_ids(self) -> list[str]:
        return list(self.positions.keys())

    def get_positions_dataframe(self) -> pd.DataFrame:
        if not self.positions:
            return pd.DataFrame()

        # Group positions by condition_id (market)
        by_market: dict[str, list[Position]] = defaultdict(list)
        for p in self.positions.values():
            by_market[p.condition_id].append(p)

        rows = []
        for positions in by_market.values():
            first = positions[0]
            slug = first.event_slug or first.slug
            url = f"https://polymarket.com/event/{slug}" if slug else ""

            total_value = sum(p.current_value for p in positions)
            total_cost = sum(p.initial_value for p in positions)
            total_pnl = sum(p.cash_pnl for p in positions)
            total_realized = sum(p.realized_pnl for p in positions)
            pnl_pct = (total_pnl / total_cost * 100) if total_cost > 0 else 0.0
            total_size = sum(p.size for p in positions)

            # Sort positions by outcome alphabetically within the group.
            # First alphabetically = red/left (e.g. "Down", "No"),
            # last = green/right (e.g. "Up", "Yes").
            sorted_group = sorted(positions, key=lambda p: p.outcome)
            first_size = sorted_group[0].size
            last_size = sorted_group[-1].size if len(sorted_group) > 1 else 0.0
            red_pct = (first_size / total_size * 100) if total_size > 0 else 0.0
            green_pct = (last_size / total_size * 100) if total_size > 0 else 0.0
            if len(sorted_group) == 1:
                # Single side: all green if positive-sounding, all red otherwise
                red_pct = 0.0
                green_pct = 100.0

            bar_width = 10
            red_blocks = round(red_pct / 100 * bar_width)
            green_blocks = bar_width - red_blocks
            exposure_bar = "🟥" * red_blocks + "🟩" * green_blocks

            if len(positions) == 1:
                outcome = first.outcome
                size_str = f"{first.size:.2f} {first.outcome}"
                avg_price = first.avg_price
                cur_price = first.cur_price
            else:
                outcomes = sorted(p.outcome for p in positions)
                outcome = " / ".join(outcomes)
                size_parts = [f"{p.size:.2f} {p.outcome}" for p in
                              sorted(positions, key=lambda p: p.outcome)]
                size_str = ", ".join(size_parts)
                avg_price = sum(p.avg_price * p.size for p in positions) / total_size if total_size > 0 else 0.0
                cur_price = sum(p.cur_price * p.size for p in positions) / total_size if total_size > 0 else 0.0

            rows.append(
                {
                    "Market": first.title,
                    "Outcome": outcome,
                    "Size": size_str,
                    "Exposure": exposure_bar,
                    "No %": red_pct,
                    "Yes %": green_pct,
                    "Avg Price": avg_price,
                    "Cur Price": cur_price,
                    "Value": total_value,
                    "Cost": total_cost,
                    "P&L": total_pnl,
                    "P&L %": pnl_pct,
                    "Realized": total_realized,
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
                    "Cost": t.size * t.price,
                    "Link": url,
                }
            )
        return pd.DataFrame(rows)

    def get_pnl_chart_data(self) -> pd.DataFrame:
        if not self.pnl_history:
            return pd.DataFrame()
        baseline = self._baseline_pnl.total_pnl if self._baseline_pnl else 0.0
        df = pd.DataFrame(self.pnl_history, columns=["time", "pnl"])
        df["pnl"] = df["pnl"] - baseline
        return df
