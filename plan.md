# Polymarket P&L Dashboard — Implementation Plan

## Overview
Build a Streamlit dashboard that monitors account `0x63ce342161250d705dc0b16df89036c8e5f9ba9a` ("0x8dxd") in real-time, showing realized/unrealized P&L per market using the Polymarket Data API and CLOB WebSocket.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  Streamlit App                       │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ Summary  │  │ Per-Market   │  │  Live Feed    │  │
│  │ P&L Card │  │ P&L Table    │  │  (trades)     │  │
│  └──────────┘  └──────────────┘  └───────────────┘  │
└────────────┬──────────────┬──────────────┬──────────┘
             │              │              │
     ┌───────▼───────┐     │     ┌────────▼────────┐
     │  Data API     │     │     │  CLOB WebSocket  │
     │  (REST poll)  │     │     │  (market channel)│
     │  /positions   │     │     │  price updates   │
     │  /activity    │     │     └─────────────────┘
     └───────────────┘     │
                    ┌──────▼──────┐
                    │ PortfolioTracker │
                    │ (state mgmt)    │
                    └─────────────────┘
```

## Data Sources

1. **REST API** (polled every ~10s via `st.fragment` auto-rerun):
   - `GET https://data-api.polymarket.com/positions?user=0x63ce...` — all current positions with P&L fields (avgPrice, cashPnl, realizedPnl, curPrice, size, etc.)
   - `GET https://data-api.polymarket.com/activity?user=0x63ce...` — recent trade activity

2. **WebSocket** (real-time via background thread):
   - `wss://ws-subscriptions-clob.polymarket.com/ws/market` — subscribe to price changes for held assets
   - Provides live `last_trade_price` and `price_change` events to update P&L between REST polls

## File Structure

```
Polymarket/
├── CLAUDE.md
├── requirements.txt          # streamlit, websockets, pandas, requests
├── app.py                    # Streamlit entry point
├── polymarket/
│   ├── __init__.py
│   ├── api.py                # REST API client (positions, activity)
│   ├── websocket_client.py   # CLOB WebSocket client (price stream)
│   └── portfolio.py          # P&L calculation & state management
```

## Implementation Steps

### Step 1: Project Setup
- Create `requirements.txt` with: `streamlit`, `pandas`, `requests`, `websockets`
- Create `polymarket/` package

### Step 2: REST API Client (`polymarket/api.py`)
- `fetch_positions(user_address)` → list of position dicts
  - Calls `data-api.polymarket.com/positions?user={addr}`
  - Returns all fields: size, avgPrice, initialValue, currentValue, cashPnl, percentPnl, realizedPnl, curPrice, outcome, title, slug, conditionId, asset
- `fetch_activity(user_address, limit=50)` → list of recent trades
  - Calls `data-api.polymarket.com/activity?user={addr}&limit={n}`
  - Returns: timestamp, side, price, size, usdcSize, outcome, title

### Step 3: Portfolio Tracker (`polymarket/portfolio.py`)
- `PortfolioTracker` class that takes raw positions and computes:
  - **Per-market aggregation**: Group positions by conditionId/title, combine YES/NO sides
  - **Unrealized P&L**: `currentValue - initialValue` (from API, updated with live prices)
  - **Realized P&L**: From API's `realizedPnl` field
  - **Total P&L**: realized + unrealized
  - **Cost basis**: initialValue (total invested)
  - **Current value**: size × curPrice
- Method to update prices from WebSocket data

### Step 4: WebSocket Client (`polymarket/websocket_client.py`)
- Background thread connecting to `wss://ws-subscriptions-clob.polymarket.com/ws/market`
- Subscribe to asset_ids from current positions
- On `price_change` / `last_trade_price` events → update a shared price dict
- Auto-reconnect on disconnect
- Heartbeat ping every 10s

### Step 5: Streamlit Dashboard (`app.py`)
- **Header**: Account address, display name, total portfolio value
- **Summary Cards** (top row):
  - Total Unrealized P&L (with color)
  - Total Realized P&L
  - Total P&L (realized + unrealized)
  - Number of active positions
- **Per-Market P&L Table** (main section):
  - Columns: Market Title, Outcome, Size, Avg Price, Current Price, Cost Basis, Current Value, Unrealized P&L, Realized P&L, Total P&L
  - Color-coded P&L (green/red)
  - Sortable by any column
- **Live Trade Feed** (sidebar or bottom):
  - Recent trades from activity API
  - Timestamp, market, side (BUY/SELL), price, size
- Auto-refresh every 10 seconds using `st.fragment` with `run_every`

## P&L Calculation Details

The Data API already provides pre-calculated P&L fields per position:
- `cashPnl` = unrealized P&L in USDC
- `percentPnl` = unrealized P&L as %
- `realizedPnl` = realized P&L from sells/redemptions
- `initialValue` = cost basis
- `currentValue` = current market value

We aggregate these by market (conditionId) since a user can hold both YES and NO tokens in the same market.

## Key Design Decisions

1. **REST-first approach**: The Data API already computes P&L server-side, so we use that as the source of truth and supplement with WebSocket for faster price updates between polls.
2. **No auth required**: Positions and activity endpoints are public (only need the wallet address). Market WebSocket is also public.
3. **Per-market grouping**: Since this account trades both sides of markets, we group by conditionId to show net exposure per market.
