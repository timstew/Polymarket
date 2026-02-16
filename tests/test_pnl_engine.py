import pytest

from src.models import Position, PriceUpdate, Trade
from src.pnl_engine import PnLEngine


@pytest.fixture
def engine():
    return PnLEngine()


@pytest.fixture
def two_positions():
    return [
        Position(
            asset="token_a",
            condition_id="0xaaa",
            outcome="Yes",
            size=100.0,
            avg_price=0.45,
            cur_price=0.57,
            initial_value=45.0,
            current_value=57.0,
            cash_pnl=12.0,
            percent_pnl=26.67,
            realized_pnl=5.50,
            title="Market A",
            slug="market-a",
        ),
        Position(
            asset="token_b",
            condition_id="0xbbb",
            outcome="No",
            size=200.0,
            avg_price=0.30,
            cur_price=0.25,
            initial_value=60.0,
            current_value=50.0,
            cash_pnl=-10.0,
            percent_pnl=-16.67,
            realized_pnl=0.0,
            title="Market B",
            slug="market-b",
        ),
    ]


class TestLoadPositions:
    def test_loads_from_raw_api_data(self, engine, sample_position_response):
        engine.load_positions_from_raw(sample_position_response)
        assert len(engine.positions) == 2
        assert "52114319501245915516055106046884209969926127482827954674443846427813813222426" in engine.positions

    def test_replaces_existing_positions(self, engine, sample_position_response):
        engine.load_positions_from_raw(sample_position_response)
        assert len(engine.positions) == 2

        engine.load_positions_from_raw([sample_position_response[0]])
        assert len(engine.positions) == 1

    def test_empty_data(self, engine):
        engine.load_positions_from_raw([])
        assert len(engine.positions) == 0


class TestLoadPositionObjects:
    def test_loads_position_objects(self, engine, two_positions):
        engine.load_positions(two_positions)
        assert len(engine.positions) == 2
        assert "token_a" in engine.positions
        assert "token_b" in engine.positions


class TestApplyPriceUpdate:
    def test_updates_existing_position(self, engine, two_positions):
        engine.load_positions(two_positions)

        update = PriceUpdate(asset_id="token_a", price=0.70, timestamp="1000")
        result = engine.apply_price_update(update)

        assert result == "0xaaa"
        p = engine.positions["token_a"]
        assert p.cur_price == 0.70
        assert p.current_value == pytest.approx(70.0)
        assert p.cash_pnl == pytest.approx(25.0)  # 70 - 45
        assert p.percent_pnl == pytest.approx(55.555, rel=0.01)  # 25/45*100

    def test_returns_none_for_unknown_asset(self, engine, two_positions):
        engine.load_positions(two_positions)
        update = PriceUpdate(asset_id="token_unknown", price=0.50, timestamp="1000")
        result = engine.apply_price_update(update)
        assert result is None

    def test_handles_price_drop_to_zero(self, engine, two_positions):
        engine.load_positions(two_positions)
        update = PriceUpdate(asset_id="token_a", price=0.0, timestamp="1000")
        engine.apply_price_update(update)

        p = engine.positions["token_a"]
        assert p.cur_price == 0.0
        assert p.current_value == 0.0
        assert p.cash_pnl == -45.0
        assert p.percent_pnl == pytest.approx(-100.0)

    def test_handles_price_to_one(self, engine, two_positions):
        engine.load_positions(two_positions)
        update = PriceUpdate(asset_id="token_a", price=1.0, timestamp="1000")
        engine.apply_price_update(update)

        p = engine.positions["token_a"]
        assert p.cur_price == 1.0
        assert p.current_value == 100.0
        assert p.cash_pnl == 55.0  # 100 - 45


class TestPortfolioSummary:
    def test_aggregates_correctly(self, engine, two_positions):
        engine.load_positions(two_positions)
        summary = engine.get_portfolio_summary()

        assert summary.total_invested == pytest.approx(105.0)  # 45 + 60
        assert summary.total_current_value == pytest.approx(107.0)  # 57 + 50
        assert summary.total_unrealized_pnl == pytest.approx(2.0)  # 12 + (-10)
        assert summary.total_realized_pnl == pytest.approx(5.50)
        assert summary.total_pnl == pytest.approx(7.50)  # 2 + 5.5
        assert summary.total_pnl_percent == pytest.approx(7.142857, rel=0.01)
        assert summary.num_positions == 2

    def test_empty_portfolio(self, engine):
        summary = engine.get_portfolio_summary()
        assert summary.total_invested == 0.0
        assert summary.total_pnl == 0.0
        assert summary.total_pnl_percent == 0.0
        assert summary.num_positions == 0

    def test_num_positions_counts_markets(self, engine, sample_same_market_positions):
        """num_positions should count unique markets (condition_ids), not tokens."""
        engine.load_positions(sample_same_market_positions)
        summary = engine.get_portfolio_summary()
        # 2 tokens but 1 market (same condition_id)
        assert summary.num_positions == 1

    def test_includes_closed_realized_pnl(self, engine, two_positions):
        """Total realized includes both open position realized + closed market realized."""
        engine.load_positions(two_positions)
        engine.closed_realized_pnl = 1000.0
        summary = engine.get_portfolio_summary()

        # Open realized: 5.50 + 0.0 = 5.50, plus closed: 1000.0
        assert summary.total_realized_pnl == pytest.approx(1005.50)
        # Total: unrealized 2.0 + realized 1005.50 = 1007.50
        assert summary.total_pnl == pytest.approx(1007.50)

    def test_closed_pnl_zero_by_default(self, engine, two_positions):
        """Without closed positions, realized is just from open positions."""
        engine.load_positions(two_positions)
        summary = engine.get_portfolio_summary()
        assert summary.total_realized_pnl == pytest.approx(5.50)


class TestLoadTrades:
    def test_loads_trades_from_raw(self, engine, sample_trade_response):
        new_trades = engine.load_trades_from_raw(sample_trade_response)
        assert len(new_trades) == 2
        assert len(engine.trades) == 2
        assert all(isinstance(t, Trade) for t in new_trades)

    def test_tracks_last_timestamp(self, engine, sample_trade_response):
        engine.load_trades_from_raw(sample_trade_response)
        assert engine.last_trade_timestamp == 1672290801

    def test_appends_new_trades(self, engine, sample_trade_response):
        engine.load_trades_from_raw(sample_trade_response)
        assert len(engine.trades) == 2

        more = [
            {
                "side": "SELL",
                "asset": "token_c",
                "conditionId": "0xccc",
                "size": 25.0,
                "price": 0.80,
                "timestamp": 1672290901,
                "title": "Market C",
                "outcome": "Yes",
                "transactionHash": "0xghi789",
            }
        ]
        new = engine.load_trades_from_raw(more)
        assert len(new) == 1
        assert len(engine.trades) == 3
        assert engine.last_trade_timestamp == 1672290901

    def test_empty_trades(self, engine):
        new = engine.load_trades_from_raw([])
        assert new == []
        assert engine.trades == []

    def test_deduplicates_by_transaction_hash(self, engine, sample_trade_response):
        engine.load_trades_from_raw(sample_trade_response)
        assert len(engine.trades) == 2

        # Load same trades again — should not duplicate
        new = engine.load_trades_from_raw(sample_trade_response)
        assert len(new) == 0
        assert len(engine.trades) == 2

    def test_dedup_allows_new_trades(self, engine, sample_trade_response):
        engine.load_trades_from_raw(sample_trade_response)

        new_trade = [{
            "side": "SELL",
            "asset": "token_new",
            "conditionId": "0xnew",
            "size": 10.0,
            "price": 0.90,
            "timestamp": 1672291000,
            "title": "New Market",
            "outcome": "Yes",
            "transactionHash": "0xbrand_new",
        }]
        new = engine.load_trades_from_raw(new_trade)
        assert len(new) == 1
        assert len(engine.trades) == 3


class TestPnLHistory:
    def test_snapshot_records_total_pnl(self, engine, two_positions):
        engine.load_positions(two_positions)
        engine.snapshot_pnl()
        assert len(engine.pnl_history) == 1
        ts, pnl = engine.pnl_history[0]
        assert pnl == pytest.approx(7.5)  # unrealized 2 + realized 5.5

    def test_multiple_snapshots(self, engine, two_positions):
        engine.load_positions(two_positions)
        engine.snapshot_pnl()
        engine.snapshot_pnl()
        engine.snapshot_pnl()
        assert len(engine.pnl_history) == 3


class TestDataFrames:
    def test_positions_dataframe(self, engine, two_positions):
        """Two positions with different condition_ids → 2 rows (one per market)."""
        engine.load_positions(two_positions)
        df = engine.get_positions_dataframe()
        assert len(df) == 2
        assert "Market" in df.columns
        assert "P&L" in df.columns
        assert "P&L %" in df.columns
        assert "Link" in df.columns

    def test_positions_dataframe_empty(self, engine):
        df = engine.get_positions_dataframe()
        assert len(df) == 0

    def test_positions_dataframe_consolidates_same_market(
        self, engine, sample_same_market_positions
    ):
        """Yes + No of same market (same condition_id) → 1 consolidated row."""
        engine.load_positions(sample_same_market_positions)
        df = engine.get_positions_dataframe()
        assert len(df) == 1

        row = df.iloc[0]
        assert row["Market"] == "Market A"
        # Combined P&L: 12.0 + (-6.0) = 6.0
        assert row["P&L"] == pytest.approx(6.0)
        # Combined Value: 57.0 + 21.5 = 78.5
        assert row["Value"] == pytest.approx(78.5)
        # Combined Cost: 45.0 + 27.5 = 72.5
        assert row["Cost"] == pytest.approx(72.5)
        # P&L %: 6.0 / 72.5 * 100 = 8.2758...
        assert row["P&L %"] == pytest.approx(8.2758, rel=0.01)
        # Combined Realized: 5.50 + 2.0 = 7.50
        assert row["Realized"] == pytest.approx(7.50)
        # Outcome should show both sides
        assert "Yes" in row["Outcome"]
        assert "No" in row["Outcome"]
        # Size should describe both sides
        assert "Yes" in str(row["Size"])
        assert "No" in str(row["Size"])
        # Bar columns: Yes=100/(100+50)=66.67%, No=50/(100+50)=33.33%
        assert row["Yes %"] == pytest.approx(66.67, rel=0.01)
        assert row["No %"] == pytest.approx(33.33, rel=0.01)
        # Exposure bar: 3 red + 7 green (rounded from 33%/67%)
        assert "🟥" in row["Exposure"]
        assert "🟩" in row["Exposure"]

    def test_positions_dataframe_mixed(self, engine, sample_same_market_positions):
        """2 positions sharing a market + 1 standalone → 2 rows."""
        standalone = Position(
            asset="token_c",
            condition_id="0xbbb",
            outcome="Yes",
            size=30.0,
            avg_price=0.60,
            cur_price=0.70,
            initial_value=18.0,
            current_value=21.0,
            cash_pnl=3.0,
            percent_pnl=16.67,
            realized_pnl=0.0,
            title="Market B",
            slug="market-b",
        )
        all_positions = sample_same_market_positions + [standalone]
        engine.load_positions(all_positions)
        df = engine.get_positions_dataframe()
        assert len(df) == 2
        markets = set(df["Market"].tolist())
        assert markets == {"Market A", "Market B"}

    def test_positions_dataframe_single_side(self, engine, two_positions):
        """Single-side position shows simple outcome."""
        engine.load_positions([two_positions[0]])
        df = engine.get_positions_dataframe()
        assert len(df) == 1
        row = df.iloc[0]
        assert row["Outcome"] == "Yes"
        assert "100" in str(row["Size"])
        # Single Yes position: Yes=100%, No=0%
        assert row["Yes %"] == pytest.approx(100.0)
        assert row["No %"] == pytest.approx(0.0)
        # All green bar
        assert "🟥" not in row["Exposure"]
        assert "🟩" in row["Exposure"]

    def test_positions_dataframe_single_no_side(self, engine, two_positions):
        """Single No position: still all green (single-side = all green)."""
        engine.load_positions([two_positions[1]])  # Market B, No
        df = engine.get_positions_dataframe()
        row = df.iloc[0]
        # Single side always shows all green
        assert row["Yes %"] == pytest.approx(100.0)
        assert row["No %"] == pytest.approx(0.0)
        assert "🟥" not in row["Exposure"]
        assert "🟩" in row["Exposure"]

    def test_trades_dataframe(self, engine, sample_trade_response):
        engine.load_trades_from_raw(sample_trade_response)
        df = engine.get_trades_dataframe()
        assert len(df) == 2
        assert "Side" in df.columns
        assert "Price" in df.columns
        assert "Cost" in df.columns
        assert "Link" in df.columns
        # Cost = Size * Price (50 * 0.45 = 22.50)
        assert df.iloc[0]["Cost"] == pytest.approx(22.50)

    def test_trades_dataframe_limit(self, engine, sample_trade_response):
        engine.load_trades_from_raw(sample_trade_response)
        df = engine.get_trades_dataframe(limit=1)
        assert len(df) == 1


class TestGetAssetIds:
    def test_returns_all_asset_ids(self, engine, two_positions):
        engine.load_positions(two_positions)
        asset_ids = engine.get_asset_ids()
        assert set(asset_ids) == {"token_a", "token_b"}

    def test_empty_when_no_positions(self, engine):
        assert engine.get_asset_ids() == []


class TestSessionDeltas:
    def test_tracks_total_delta(self, engine, two_positions):
        """total_delta = current total_pnl minus baseline total_pnl."""
        engine.load_positions(two_positions)
        engine.capture_baseline()

        # Simulate a price increase on token_a (0.45 → 0.70)
        update = PriceUpdate(asset_id="token_a", price=0.70, timestamp="1000")
        engine.apply_price_update(update)

        deltas = engine.get_session_deltas()
        # Baseline total_pnl was 7.50 (unrealized 2.0 + realized 5.50)
        # After update: token_a cash_pnl = 70 - 45 = 25, token_b = -10
        # New unrealized = 15, realized still 5.50, total = 20.50
        # Delta = 20.50 - 7.50 = 13.0
        assert deltas["total_delta"] == pytest.approx(13.0)
        # Realized didn't change (only price moved, no trades)
        assert deltas["realized_delta"] == pytest.approx(0.0)

    def test_no_baseline_returns_zeros(self, engine):
        deltas = engine.get_session_deltas()
        assert deltas["realized_delta"] == 0.0
        assert deltas["total_delta"] == 0.0

    def test_no_change_returns_zeros(self, engine, two_positions):
        engine.load_positions(two_positions)
        engine.capture_baseline()
        deltas = engine.get_session_deltas()
        assert deltas["realized_delta"] == pytest.approx(0.0)
        assert deltas["total_delta"] == pytest.approx(0.0)
