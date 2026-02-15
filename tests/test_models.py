from datetime import datetime

from src.models import Position, PortfolioSummary, PriceUpdate, Trade


class TestPosition:
    def test_create_position(self):
        p = Position(
            asset="token123",
            condition_id="0xabc",
            outcome="Yes",
            size=100.0,
            avg_price=0.45,
            cur_price=0.57,
            initial_value=45.0,
            current_value=57.0,
            cash_pnl=12.0,
            percent_pnl=26.67,
            realized_pnl=5.50,
            title="Will BTC reach 100k?",
            slug="btc-100k",
        )
        assert p.asset == "token123"
        assert p.condition_id == "0xabc"
        assert p.outcome == "Yes"
        assert p.size == 100.0
        assert p.avg_price == 0.45
        assert p.cur_price == 0.57
        assert p.initial_value == 45.0
        assert p.current_value == 57.0
        assert p.cash_pnl == 12.0
        assert p.percent_pnl == 26.67
        assert p.realized_pnl == 5.50
        assert p.title == "Will BTC reach 100k?"
        assert p.slug == "btc-100k"

    def test_position_defaults(self):
        p = Position(
            asset="t1",
            condition_id="0x1",
            outcome="No",
            size=10.0,
            avg_price=0.5,
            cur_price=0.5,
            initial_value=5.0,
            current_value=5.0,
            cash_pnl=0.0,
            percent_pnl=0.0,
            realized_pnl=0.0,
            title="Test",
            slug="test",
        )
        assert p.event_slug == ""
        assert p.end_date is None
        assert isinstance(p.last_updated, datetime)


class TestTrade:
    def test_create_trade(self):
        t = Trade(
            side="BUY",
            asset="token456",
            condition_id="0xdef",
            size=50.0,
            price=0.60,
            timestamp=1672290701,
            title="Some market",
            outcome="Yes",
            transaction_hash="0xtx123",
        )
        assert t.side == "BUY"
        assert t.size == 50.0
        assert t.price == 0.60
        assert t.transaction_hash == "0xtx123"

    def test_trade_default_tx_hash(self):
        t = Trade(
            side="SELL",
            asset="t1",
            condition_id="0x1",
            size=10.0,
            price=0.5,
            timestamp=1000,
            title="Test",
            outcome="No",
        )
        assert t.transaction_hash == ""


class TestPortfolioSummary:
    def test_create_summary(self):
        s = PortfolioSummary(
            total_invested=100.0,
            total_current_value=120.0,
            total_unrealized_pnl=20.0,
            total_realized_pnl=5.0,
            total_pnl=25.0,
            total_pnl_percent=25.0,
            num_positions=3,
        )
        assert s.total_invested == 100.0
        assert s.total_pnl == 25.0
        assert s.num_positions == 3
        assert isinstance(s.last_updated, datetime)


class TestPriceUpdate:
    def test_create_price_update(self):
        pu = PriceUpdate(
            asset_id="token789",
            price=0.65,
            timestamp="1672290701000",
        )
        assert pu.asset_id == "token789"
        assert pu.price == 0.65
        assert pu.timestamp == "1672290701000"
