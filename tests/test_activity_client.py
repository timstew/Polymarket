import json
import queue

import pytest

from src.activity_client import ActivitySocket
from src.models import ActivityEvent


@pytest.fixture
def activity_queue():
    return queue.Queue()


@pytest.fixture
def socket(activity_queue):
    return ActivitySocket(activity_queue, target_address="0xuser123")


class TestBuildSubscriptionMessage:
    def test_subscribes_to_activity_topic(self, socket):
        msg = socket.build_subscription_message()
        parsed = json.loads(msg)
        assert parsed["action"] == "subscribe"
        assert len(parsed["subscriptions"]) == 1
        assert parsed["subscriptions"][0]["topic"] == "activity"
        assert parsed["subscriptions"][0]["type"] == "*"


class TestParseActivityMessage:
    def test_parses_trade_activity(self, socket):
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xuser123",
                "proxyWallet": "0xuser123",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "BUY",
                "size": "50.0",
                "usdcSize": "22.50",
                "price": "0.45",
                "timestamp": 1700000000,
                "title": "Will X happen?",
                "outcome": "Yes",
                "slug": "will-x-happen",
                "eventSlug": "x-event",
                "transactionHash": "0xtx123",
            },
        })
        result = socket.parse_activity_message(msg)
        assert isinstance(result, ActivityEvent)
        assert result.user == "0xuser123"
        assert result.asset == "token_abc"
        assert result.side == "BUY"
        assert result.size == 50.0
        assert result.usdc_size == 22.50
        assert result.price == 0.45
        assert result.title == "Will X happen?"
        assert result.transaction_hash == "0xtx123"

    def test_filters_by_target_address_user_field(self, socket):
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xother_user",
                "proxyWallet": "0xother_proxy",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "BUY",
                "size": "10.0",
                "usdcSize": "5.0",
                "price": "0.50",
                "timestamp": 1700000000,
                "title": "Some Market",
                "outcome": "Yes",
            },
        })
        result = socket.parse_activity_message(msg)
        assert result is None

    def test_matches_proxy_wallet_field(self, socket):
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xdifferent_eoa",
                "proxyWallet": "0xuser123",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "SELL",
                "size": "25.0",
                "usdcSize": "12.0",
                "price": "0.48",
                "timestamp": 1700000001,
                "title": "Another Market",
                "outcome": "No",
            },
        })
        result = socket.parse_activity_message(msg)
        assert isinstance(result, ActivityEvent)
        assert result.side == "SELL"
        assert result.proxy_wallet == "0xuser123"

    def test_case_insensitive_address_match(self, socket):
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xUSER123",
                "proxyWallet": "0xother",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "BUY",
                "size": "10.0",
                "usdcSize": "5.0",
                "price": "0.50",
                "timestamp": 1700000000,
                "title": "Market",
                "outcome": "Yes",
            },
        })
        result = socket.parse_activity_message(msg)
        assert isinstance(result, ActivityEvent)

    def test_ignores_non_activity_topic(self, socket):
        msg = json.dumps({
            "topic": "something_else",
            "payload": {"user": "0xuser123"},
        })
        result = socket.parse_activity_message(msg)
        assert result is None

    def test_handles_invalid_json(self, socket):
        result = socket.parse_activity_message("not json")
        assert result is None

    def test_handles_missing_payload(self, socket):
        msg = json.dumps({"topic": "activity"})
        result = socket.parse_activity_message(msg)
        assert result is None

    def test_handles_missing_required_fields(self, socket):
        msg = json.dumps({
            "topic": "activity",
            "payload": {"user": "0xuser123"},
        })
        result = socket.parse_activity_message(msg)
        assert result is None

    def test_handles_numeric_strings(self, socket):
        """Size, price, usdcSize come as strings from WS — should parse to float."""
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xuser123",
                "proxyWallet": "0xuser123",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "BUY",
                "size": "100",
                "usdcSize": "45.00",
                "price": "0.45",
                "timestamp": 1700000000,
                "title": "Market",
                "outcome": "Yes",
            },
        })
        result = socket.parse_activity_message(msg)
        assert result.size == 100.0
        assert result.usdc_size == 45.0
        assert result.price == 0.45


class TestOnMessage:
    def test_enqueues_matching_activity(self, socket, activity_queue):
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xuser123",
                "proxyWallet": "0xuser123",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "BUY",
                "size": "50.0",
                "usdcSize": "22.50",
                "price": "0.45",
                "timestamp": 1700000000,
                "title": "Market",
                "outcome": "Yes",
            },
        })
        socket._on_message(None, msg)
        assert not activity_queue.empty()
        event = activity_queue.get_nowait()
        assert isinstance(event, ActivityEvent)

    def test_does_not_enqueue_non_matching(self, socket, activity_queue):
        msg = json.dumps({
            "topic": "activity",
            "payload": {
                "user": "0xother",
                "proxyWallet": "0xother",
                "asset": "token_abc",
                "conditionId": "0xcond",
                "side": "BUY",
                "size": "10.0",
                "usdcSize": "5.0",
                "price": "0.50",
                "timestamp": 1700000000,
                "title": "Market",
                "outcome": "Yes",
            },
        })
        socket._on_message(None, msg)
        assert activity_queue.empty()


class TestSetTargetAddress:
    def test_update_target_address(self, socket):
        socket.set_target_address("0xnew_addr")
        assert socket._target_address == "0xnew_addr"

    def test_lowercases_address(self, socket):
        socket.set_target_address("0xABC123")
        assert socket._target_address == "0xabc123"


class TestConvertToTrade:
    def test_converts_activity_to_trade(self, socket):
        from src.models import Trade
        event = ActivityEvent(
            user="0xuser123",
            proxy_wallet="0xuser123",
            asset="token_abc",
            condition_id="0xcond",
            side="BUY",
            size=50.0,
            usdc_size=22.50,
            price=0.45,
            timestamp=1700000000,
            title="Will X happen?",
            outcome="Yes",
            slug="will-x-happen",
            event_slug="x-event",
            transaction_hash="0xtx123",
        )
        trade = socket.activity_to_trade(event)
        assert isinstance(trade, Trade)
        assert trade.side == "BUY"
        assert trade.asset == "token_abc"
        assert trade.condition_id == "0xcond"
        assert trade.size == 50.0
        assert trade.price == 0.45
        assert trade.timestamp == 1700000000
        assert trade.title == "Will X happen?"
        assert trade.outcome == "Yes"
        assert trade.slug == "will-x-happen"
        assert trade.event_slug == "x-event"
        assert trade.transaction_hash == "0xtx123"
