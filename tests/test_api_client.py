from unittest.mock import MagicMock, patch

import pytest

from src.api_client import PolymarketDataClient
from src.models import ActivityEvent, Position, Trade


class TestGetPositions:
    def test_returns_positions(self, sample_position_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_position_response):
            positions = client.get_positions("0xuser123")

        assert len(positions) == 2
        assert all(isinstance(p, Position) for p in positions)

    def test_position_fields_mapped_correctly(self, sample_position_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_position_response):
            positions = client.get_positions("0xuser123")

        p = positions[0]
        assert p.asset == "52114319501245915516055106046884209969926127482827954674443846427813813222426"
        assert p.condition_id == "0xbd31dc8a20211944f6b70f31557f1001557b59905b7738480ca09bd4532f84af"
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
        assert p.event_slug == "btc-price"
        assert p.end_date == "2026-12-31T00:00:00Z"

    def test_negative_pnl_position(self, sample_position_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_position_response):
            positions = client.get_positions("0xuser123")

        p = positions[1]
        assert p.cash_pnl == -10.0
        assert p.percent_pnl == -16.67
        assert p.outcome == "No"

    def test_empty_positions(self, sample_empty_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_empty_response):
            positions = client.get_positions("0xuser123")

        assert positions == []

    def test_passes_correct_params(self):
        client = PolymarketDataClient()
        mock_get = MagicMock(return_value=[])
        client._get_json = mock_get
        client.get_positions("0xuser123")

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        url = call_args[0][0]
        params = call_args[1]["params"]
        assert "positions" in url
        assert params["user"] == "0xuser123"
        assert "limit" in params
        assert "sizeThreshold" in params


class TestGetTrades:
    def test_returns_trades(self, sample_trade_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_trade_response):
            trades = client.get_trades("0xuser123")

        assert len(trades) == 2
        assert all(isinstance(t, Trade) for t in trades)

    def test_trade_fields_mapped_correctly(self, sample_trade_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_trade_response):
            trades = client.get_trades("0xuser123")

        t = trades[0]
        assert t.side == "BUY"
        assert t.size == 50.0
        assert t.price == 0.45
        assert t.timestamp == 1672290701
        assert t.title == "Will BTC reach 100k?"
        assert t.outcome == "Yes"
        assert t.transaction_hash == "0xabc123"

    def test_empty_trades(self, sample_empty_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_empty_response):
            trades = client.get_trades("0xuser123")

        assert trades == []

    def test_passes_after_timestamp(self, sample_empty_response):
        client = PolymarketDataClient()
        mock_get = MagicMock(return_value=[])
        client._get_json = mock_get
        client.get_trades("0xuser123", after_timestamp=1672290700)

        params = mock_get.call_args[1]["params"]
        assert params["after"] == 1672290700

    def test_omits_after_when_none(self, sample_empty_response):
        client = PolymarketDataClient()
        mock_get = MagicMock(return_value=[])
        client._get_json = mock_get
        client.get_trades("0xuser123")

        params = mock_get.call_args[1]["params"]
        assert "after" not in params


class TestGetClosedPositionsPnl:
    def test_returns_total_realized_pnl(self, sample_closed_positions_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_closed_positions_response):
            total = client.get_closed_positions_pnl("0xuser123")

        assert total == pytest.approx(43653.99)  # 41153.99 + 2500.00

    def test_empty_closed_positions(self, sample_empty_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_empty_response):
            total = client.get_closed_positions_pnl("0xuser123")

        assert total == 0.0

    def test_passes_correct_params(self):
        client = PolymarketDataClient()
        mock_get = MagicMock(return_value=[])
        client._get_json = mock_get
        client.get_closed_positions_pnl("0xuser123")

        call_args = mock_get.call_args
        url = call_args[0][0]
        params = call_args[1]["params"]
        assert "closed-positions" in url
        assert params["user"] == "0xuser123"


class TestGetActivity:
    def test_returns_activity_events(self, sample_activity_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_activity_response):
            events = client.get_activity("0xuser123")

        assert len(events) == 2
        assert all(isinstance(e, ActivityEvent) for e in events)

    def test_activity_fields_mapped_correctly(self, sample_activity_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_activity_response):
            events = client.get_activity("0xuser123")

        e = events[0]
        assert e.user == "0xuser123"
        assert e.proxy_wallet == "0xuser123"
        assert e.side == "BUY"
        assert e.size == 50.0
        assert e.usdc_size == 22.50
        assert e.price == 0.45
        assert e.timestamp == 1672290701
        assert e.title == "Will BTC reach 100k?"
        assert e.slug == "btc-100k"
        assert e.event_slug == "btc-price"
        assert e.transaction_hash == "0xabc123"

    def test_empty_activity(self, sample_empty_response):
        client = PolymarketDataClient()
        with patch.object(client, "_get_json", return_value=sample_empty_response):
            events = client.get_activity("0xuser123")

        assert events == []

    def test_passes_correct_params(self):
        client = PolymarketDataClient()
        mock_get = MagicMock(return_value=[])
        client._get_json = mock_get
        client.get_activity("0xuser123", limit=50)

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        url = call_args[0][0]
        params = call_args[1]["params"]
        assert "activity" in url
        assert params["user"] == "0xuser123"
        assert params["limit"] == 50


class TestGetJson:
    def test_get_json_calls_requests(self):
        client = PolymarketDataClient()
        mock_response = MagicMock()
        mock_response.json.return_value = [{"foo": "bar"}]
        mock_response.raise_for_status = MagicMock()

        with patch("src.api_client.requests.Session.get", return_value=mock_response):
            result = client._get_json("https://example.com", params={"a": "b"})

        assert result == [{"foo": "bar"}]
        mock_response.raise_for_status.assert_called_once()

    def test_get_json_raises_on_http_error(self):
        client = PolymarketDataClient()
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = Exception("404 Not Found")

        with patch("src.api_client.requests.Session.get", return_value=mock_response):
            with pytest.raises(Exception, match="404 Not Found"):
                client._get_json("https://example.com")
