import json
import queue
from unittest.mock import MagicMock, patch

import pytest

from src.models import PriceUpdate
from src.websocket_client import MarketPriceSocket


@pytest.fixture
def price_queue():
    return queue.Queue()


@pytest.fixture
def socket(price_queue):
    return MarketPriceSocket(price_queue)


class TestBuildSubscriptionMessage:
    def test_initial_subscription(self, socket):
        msg = socket.build_subscription_message(["asset1", "asset2"])
        parsed = json.loads(msg)
        assert parsed["type"] == "market"
        assert set(parsed["assets_ids"]) == {"asset1", "asset2"}

    def test_empty_assets(self, socket):
        msg = socket.build_subscription_message([])
        parsed = json.loads(msg)
        assert parsed["assets_ids"] == []


class TestBuildDynamicSubscription:
    def test_subscribe_operation(self, socket):
        msg = socket.build_dynamic_message("subscribe", ["asset3"])
        parsed = json.loads(msg)
        assert parsed["operation"] == "subscribe"
        assert parsed["assets_ids"] == ["asset3"]

    def test_unsubscribe_operation(self, socket):
        msg = socket.build_dynamic_message("unsubscribe", ["asset1"])
        parsed = json.loads(msg)
        assert parsed["operation"] == "unsubscribe"
        assert parsed["assets_ids"] == ["asset1"]


class TestParseMessage:
    def test_parses_last_trade_price(self, socket):
        msg = json.dumps(
            {
                "event_type": "last_trade_price",
                "asset_id": "token123",
                "price": "0.65",
                "timestamp": "1672290701000",
                "market": "0xabc",
                "side": "BUY",
                "size": "100",
            }
        )
        result = socket.parse_message(msg)
        assert isinstance(result, PriceUpdate)
        assert result.asset_id == "token123"
        assert result.price == 0.65
        assert result.timestamp == "1672290701000"

    def test_ignores_book_event(self, socket):
        msg = json.dumps(
            {
                "event_type": "book",
                "asset_id": "token123",
                "bids": [],
                "asks": [],
            }
        )
        result = socket.parse_message(msg)
        assert result is None

    def test_ignores_price_change_event(self, socket):
        msg = json.dumps(
            {
                "event_type": "price_change",
                "market": "0xabc",
                "price_changes": [],
            }
        )
        result = socket.parse_message(msg)
        assert result is None

    def test_handles_invalid_json(self, socket):
        result = socket.parse_message("not json at all")
        assert result is None

    def test_handles_missing_fields(self, socket):
        msg = json.dumps({"event_type": "last_trade_price"})
        result = socket.parse_message(msg)
        assert result is None


class TestOnMessage:
    def test_enqueues_price_update(self, socket, price_queue):
        msg = json.dumps(
            {
                "event_type": "last_trade_price",
                "asset_id": "token123",
                "price": "0.65",
                "timestamp": "1672290701000",
                "market": "0xabc",
                "side": "BUY",
                "size": "100",
            }
        )
        socket._on_message(None, msg)
        assert not price_queue.empty()
        update = price_queue.get_nowait()
        assert isinstance(update, PriceUpdate)
        assert update.price == 0.65

    def test_does_not_enqueue_non_price_events(self, socket, price_queue):
        msg = json.dumps({"event_type": "book", "bids": [], "asks": []})
        socket._on_message(None, msg)
        assert price_queue.empty()


class TestUpdateSubscriptions:
    def test_computes_subscribe_and_unsubscribe(self, socket):
        socket._subscribed_assets = {"a", "b", "c"}
        to_sub, to_unsub = socket.compute_subscription_diff(["b", "c", "d", "e"])
        assert to_sub == {"d", "e"}
        assert to_unsub == {"a"}

    def test_no_changes_needed(self, socket):
        socket._subscribed_assets = {"a", "b"}
        to_sub, to_unsub = socket.compute_subscription_diff(["a", "b"])
        assert to_sub == set()
        assert to_unsub == set()

    def test_all_new(self, socket):
        socket._subscribed_assets = set()
        to_sub, to_unsub = socket.compute_subscription_diff(["x", "y"])
        assert to_sub == {"x", "y"}
        assert to_unsub == set()
