# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Polymarket P&L Dashboard — a Streamlit app that monitors Polymarket account positions and calculates realized/unrealized P&L per market in real time.

## Build & Development

Package management uses **uv**. No requirements.txt — all deps in `pyproject.toml`.

```bash
uv add <package>              # Add a dependency
uv add --dev <package>        # Add a dev dependency
uv run streamlit run app.py   # Run the dashboard
uv run pytest                 # Run all tests
uv run pytest -v              # Verbose test output
uv run pytest tests/test_pnl_engine.py                    # Run one test file
uv run pytest tests/test_pnl_engine.py -k "test_apply"    # Run tests matching pattern
```

## Architecture

Hybrid REST polling + WebSocket approach. No authentication required — all data is publicly accessible.

```
app.py (Streamlit)
  ├── src/api_client.py      → REST client for data-api.polymarket.com
  ├── src/pnl_engine.py      → P&L calculation, position state, portfolio aggregation
  ├── src/websocket_client.py → CLOB Market Channel WebSocket (daemon thread + queue.Queue)
  ├── src/models.py          → Dataclasses: Position, Trade, PortfolioSummary, PriceUpdate
  └── src/config.py          → Constants, URLs, polling intervals
```

**Data flow**: REST polls `/positions` and `/trades` by wallet address (every 30s / 10s). WebSocket subscribes to CLOB Market Channel for real-time `last_trade_price` events on held assets. Price updates flow through `queue.Queue` → `PnLEngine.apply_price_update()` → recalculates unrealized P&L between REST polls. `streamlit-autorefresh` triggers UI refresh every 5s.

**Key Polymarket concepts**: `conditionId` = market identifier, `asset` / `token_id` = YES or NO token within a market, each market has two token_ids. The `/positions` API returns pre-computed P&L fields (`avgPrice`, `cashPnl`, `realizedPnl`) which we trust as source of truth. Users must enter their proxy wallet address, not EOA.

## Test Strategy

All business logic is unit tested with mocked HTTP/WebSocket. Tests live in `tests/` mirroring `src/`. No real API calls in tests.
