import logging
import queue
import time

import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

logger = logging.getLogger(__name__)

from src.api_client import PolymarketDataClient
from src.config import (
    AUTOREFRESH_INTERVAL_MS,
    POSITION_POLL_INTERVAL_SEC,
    TRADE_POLL_INTERVAL_SEC,
)
from src.pnl_engine import PnLEngine
from src.websocket_client import MarketPriceSocket


def init_session_state():
    if "engine" not in st.session_state:
        st.session_state.engine = PnLEngine()
    if "api_client" not in st.session_state:
        st.session_state.api_client = PolymarketDataClient()
    if "price_queue" not in st.session_state:
        st.session_state.price_queue = queue.Queue()
    if "ws_client" not in st.session_state:
        st.session_state.ws_client = MarketPriceSocket(st.session_state.price_queue)
    if "last_position_poll" not in st.session_state:
        st.session_state.last_position_poll = 0.0
    if "last_trade_poll" not in st.session_state:
        st.session_state.last_trade_poll = 0.0
    if "current_address" not in st.session_state:
        st.session_state.current_address = ""
    if "initialized" not in st.session_state:
        st.session_state.initialized = False


def load_initial_data(address: str):
    """Fetch positions and trades on first load or address change."""
    engine = st.session_state.engine
    client = st.session_state.api_client

    try:
        positions = client.get_positions(address)
        engine.load_positions(positions)

        trades = client.get_trades(address, limit=100)
        for t in trades:
            if t.transaction_hash:
                engine._seen_tx_hashes.add(t.transaction_hash)
            engine.trades.append(t)
            engine.last_trade_timestamp = max(engine.last_trade_timestamp, t.timestamp)

        # Start WebSocket for live prices
        asset_ids = engine.get_asset_ids()
        if asset_ids:
            st.session_state.ws_client.start(asset_ids)

        st.session_state.last_position_poll = time.time()
        st.session_state.last_trade_poll = time.time()
        engine.snapshot_pnl()
        st.session_state.initialized = True
    except Exception as e:
        st.error(f"Failed to load data: {e}")


def poll_updates(address: str):
    """Periodic REST polling for positions and trades."""
    engine = st.session_state.engine
    client = st.session_state.api_client
    now = time.time()

    # Poll positions
    if now - st.session_state.last_position_poll > POSITION_POLL_INTERVAL_SEC:
        try:
            positions = client.get_positions(address)
            engine.load_positions(positions)
            # Update WS subscriptions if assets changed
            new_ids = engine.get_asset_ids()
            st.session_state.ws_client.update_subscriptions(new_ids)
            st.session_state.last_position_poll = now
        except Exception as e:
            logger.error(f"Position poll failed: {e}")

    # Poll trades
    if now - st.session_state.last_trade_poll > TRADE_POLL_INTERVAL_SEC:
        try:
            after = engine.last_trade_timestamp or None
            trades = client.get_trades(address, limit=50, after_timestamp=after)
            # Convert back to raw for dedup loading
            for t in trades:
                if t.transaction_hash not in engine._seen_tx_hashes:
                    if t.transaction_hash:
                        engine._seen_tx_hashes.add(t.transaction_hash)
                    engine.trades.append(t)
                    engine.last_trade_timestamp = max(engine.last_trade_timestamp, t.timestamp)
            st.session_state.last_trade_poll = now
        except Exception as e:
            logger.error(f"Trade poll failed: {e}")


def drain_price_queue():
    """Drain all price updates from the WebSocket queue."""
    engine = st.session_state.engine
    q = st.session_state.price_queue
    updated = False
    while not q.empty():
        try:
            update = q.get_nowait()
            engine.apply_price_update(update)
            updated = True
        except queue.Empty:
            break
    if updated:
        engine.snapshot_pnl()


def format_currency(value: float) -> str:
    return f"${value:,.2f}"


def format_pnl(value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}${value:,.2f}"


def format_pct(value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}%"


def render_dashboard():
    engine = st.session_state.engine
    summary = engine.get_portfolio_summary()

    # Portfolio summary metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Portfolio Value", format_currency(summary.total_current_value))
    with col2:
        st.metric(
            "Unrealized P&L",
            format_pnl(summary.total_unrealized_pnl),
            delta=format_pct(
                summary.total_unrealized_pnl / summary.total_invested * 100
                if summary.total_invested > 0
                else 0
            ),
        )
    with col3:
        st.metric("Realized P&L", format_pnl(summary.total_realized_pnl))
    with col4:
        st.metric(
            "Total P&L",
            format_pnl(summary.total_pnl),
            delta=format_pct(summary.total_pnl_percent),
        )
    with col5:
        st.metric("Positions", summary.num_positions)

    st.divider()

    # P&L chart and positions
    tab_positions, tab_trades, tab_chart = st.tabs(
        ["Open Positions", "Trade Feed", "P&L Chart"]
    )

    with tab_positions:
        df = engine.get_positions_dataframe()
        if df.empty:
            st.info("No open positions found.")
        else:
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Link": st.column_config.LinkColumn("Market Link", display_text="Open"),
                    "Avg Price": st.column_config.NumberColumn(format="$.4f"),
                    "Cur Price": st.column_config.NumberColumn(format="$.4f"),
                    "Value": st.column_config.NumberColumn(format="$.2f"),
                    "Cost": st.column_config.NumberColumn(format="$.2f"),
                    "P&L": st.column_config.NumberColumn(format="$%.2f"),
                    "P&L %": st.column_config.NumberColumn(format="%.2f%%"),
                    "Realized": st.column_config.NumberColumn(format="$%.2f"),
                    "Size": st.column_config.NumberColumn(format="%.2f"),
                },
            )

    with tab_trades:
        trades_df = engine.get_trades_dataframe()
        if trades_df.empty:
            st.info("No trades found.")
        else:
            st.dataframe(
                trades_df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Link": st.column_config.LinkColumn("Market Link", display_text="Open"),
                    "Size": st.column_config.NumberColumn(format="%.2f"),
                    "Price": st.column_config.NumberColumn(format="$.4f"),
                },
            )

    with tab_chart:
        chart_df = engine.get_pnl_chart_data()
        if chart_df.empty:
            st.info("P&L chart will populate as data updates.")
        else:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=chart_df["time"],
                    y=chart_df["pnl"],
                    mode="lines",
                    name="Total P&L",
                    line=dict(color="green" if chart_df["pnl"].iloc[-1] >= 0 else "red"),
                    fill="tozeroy",
                    fillcolor="rgba(0,255,0,0.1)"
                    if chart_df["pnl"].iloc[-1] >= 0
                    else "rgba(255,0,0,0.1)",
                )
            )
            fig.update_layout(
                xaxis_title="Time",
                yaxis_title="P&L ($)",
                yaxis_tickprefix="$",
                hovermode="x unified",
                margin=dict(l=0, r=0, t=30, b=0),
            )
            st.plotly_chart(fig, use_container_width=True)


def main():
    st.set_page_config(
        page_title="Polymarket P&L Dashboard",
        page_icon=":chart_with_upwards_trend:",
        layout="wide",
    )
    st.title("Polymarket P&L Dashboard")

    init_session_state()

    # Sidebar
    with st.sidebar:
        st.header("Settings")
        address = st.text_input(
            "Wallet Address",
            placeholder="0x...",
            help="Enter the Polymarket proxy wallet address (visible on profile page).",
        )
        st.caption("Use your proxy wallet address, not your EOA.")

        if st.session_state.get("initialized"):
            engine = st.session_state.engine
            st.divider()
            st.caption(f"Positions: {len(engine.positions)}")
            st.caption(f"Trades loaded: {len(engine.trades)}")
            st.caption(f"WS price updates: {st.session_state.price_queue.qsize()} queued")

    if not address:
        st.info("Enter a Polymarket wallet address in the sidebar to begin monitoring.")
        return

    # Detect address change
    if address != st.session_state.current_address:
        st.session_state.ws_client.stop()
        st.session_state.engine = PnLEngine()
        st.session_state.price_queue = queue.Queue()
        st.session_state.ws_client = MarketPriceSocket(st.session_state.price_queue)
        st.session_state.current_address = address
        st.session_state.initialized = False

    # Auto-refresh
    st_autorefresh(interval=AUTOREFRESH_INTERVAL_MS, key="auto_refresh")

    # Initial load
    if not st.session_state.initialized:
        with st.spinner("Loading positions..."):
            load_initial_data(address)

    if st.session_state.initialized:
        drain_price_queue()
        poll_updates(address)
        st.session_state.engine.snapshot_pnl()
        render_dashboard()


if __name__ == "__main__":
    main()
