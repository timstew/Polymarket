import pytest


@pytest.fixture
def sample_position_response():
    """Sample response from GET /positions?user=..."""
    return [
        {
            "proxyWallet": "0x56687bf447db6ffa42ffe2204a05edaa20f55839",
            "asset": "52114319501245915516055106046884209969926127482827954674443846427813813222426",
            "conditionId": "0xbd31dc8a20211944f6b70f31557f1001557b59905b7738480ca09bd4532f84af",
            "size": 100.0,
            "avgPrice": 0.45,
            "initialValue": 45.0,
            "currentValue": 57.0,
            "cashPnl": 12.0,
            "percentPnl": 26.67,
            "realizedPnl": 5.50,
            "curPrice": 0.57,
            "outcome": "Yes",
            "outcomeIndex": 0,
            "title": "Will BTC reach 100k?",
            "slug": "btc-100k",
            "eventSlug": "btc-price",
            "endDate": "2026-12-31T00:00:00Z",
            "totalBought": 100.0,
        },
        {
            "proxyWallet": "0x56687bf447db6ffa42ffe2204a05edaa20f55839",
            "asset": "65818619657568813209874862839028259553866531201904278629458396157563119606816",
            "conditionId": "0xdd22472e552920b8438158ea7238bfadfa4f736aa4cee91a6b86c39ead110917",
            "size": 200.0,
            "avgPrice": 0.30,
            "initialValue": 60.0,
            "currentValue": 50.0,
            "cashPnl": -10.0,
            "percentPnl": -16.67,
            "realizedPnl": 0.0,
            "curPrice": 0.25,
            "outcome": "No",
            "outcomeIndex": 1,
            "title": "Will ETH flip BTC?",
            "slug": "eth-flip-btc",
            "eventSlug": "eth-btc",
            "endDate": None,
            "totalBought": 200.0,
        },
    ]


@pytest.fixture
def sample_trade_response():
    """Sample response from GET /trades?user=..."""
    return [
        {
            "side": "BUY",
            "asset": "52114319501245915516055106046884209969926127482827954674443846427813813222426",
            "conditionId": "0xbd31dc8a20211944f6b70f31557f1001557b59905b7738480ca09bd4532f84af",
            "size": 50.0,
            "price": 0.45,
            "timestamp": 1672290701,
            "title": "Will BTC reach 100k?",
            "outcome": "Yes",
            "transactionHash": "0xabc123",
        },
        {
            "side": "BUY",
            "asset": "52114319501245915516055106046884209969926127482827954674443846427813813222426",
            "conditionId": "0xbd31dc8a20211944f6b70f31557f1001557b59905b7738480ca09bd4532f84af",
            "size": 50.0,
            "price": 0.45,
            "timestamp": 1672290801,
            "title": "Will BTC reach 100k?",
            "outcome": "Yes",
            "transactionHash": "0xdef456",
        },
    ]


@pytest.fixture
def sample_activity_response():
    """Sample response from GET /activity?user=..."""
    return [
        {
            "user": "0xuser123",
            "proxyWallet": "0xuser123",
            "asset": "52114319501245915516055106046884209969926127482827954674443846427813813222426",
            "conditionId": "0xbd31dc8a20211944f6b70f31557f1001557b59905b7738480ca09bd4532f84af",
            "side": "BUY",
            "size": "50.0",
            "usdcSize": "22.50",
            "price": "0.45",
            "timestamp": 1672290701,
            "title": "Will BTC reach 100k?",
            "outcome": "Yes",
            "slug": "btc-100k",
            "eventSlug": "btc-price",
            "transactionHash": "0xabc123",
        },
        {
            "user": "0xuser123",
            "proxyWallet": "0xuser123",
            "asset": "65818619657568813209874862839028259553866531201904278629458396157563119606816",
            "conditionId": "0xdd22472e552920b8438158ea7238bfadfa4f736aa4cee91a6b86c39ead110917",
            "side": "SELL",
            "size": "25.0",
            "usdcSize": "20.00",
            "price": "0.80",
            "timestamp": 1672290801,
            "title": "Will ETH flip BTC?",
            "outcome": "No",
            "slug": "eth-flip-btc",
            "eventSlug": "eth-btc",
            "transactionHash": "0xdef456",
        },
    ]


@pytest.fixture
def sample_same_market_positions():
    """Two positions (Yes + No) for the same market (same condition_id)."""
    from src.models import Position

    return [
        Position(
            asset="token_yes",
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
            event_slug="market-a-event",
        ),
        Position(
            asset="token_no",
            condition_id="0xaaa",
            outcome="No",
            size=50.0,
            avg_price=0.55,
            cur_price=0.43,
            initial_value=27.5,
            current_value=21.5,
            cash_pnl=-6.0,
            percent_pnl=-21.82,
            realized_pnl=2.0,
            title="Market A",
            slug="market-a",
            event_slug="market-a-event",
        ),
    ]


@pytest.fixture
def sample_closed_positions_response():
    """Sample response from GET /closed-positions?user=..."""
    return [
        {
            "asset": "token_closed_1",
            "conditionId": "0xclosed1",
            "avgPrice": 0.28,
            "totalBought": 71025.0,
            "realizedPnl": 41153.99,
            "curPrice": 1,
            "title": "Bitcoin Up or Down - Feb 9",
            "outcome": "Up",
        },
        {
            "asset": "token_closed_2",
            "conditionId": "0xclosed2",
            "avgPrice": 0.50,
            "totalBought": 5000.0,
            "realizedPnl": 2500.00,
            "curPrice": 1,
            "title": "ETH Up or Down - Feb 9",
            "outcome": "Up",
        },
    ]


@pytest.fixture
def sample_empty_response():
    return []
