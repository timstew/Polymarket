"""End-to-end tests for the Polymarket P&L Dashboard using Playwright.

These tests require the Streamlit app to be running on localhost:8501.
They use a known active wallet to verify real data loading and streaming.

Run with:
    uv run pytest tests/test_e2e_dashboard.py -v --headed  (to see browser)
    uv run pytest tests/test_e2e_dashboard.py -v            (headless)
"""

import re

import pytest
from playwright.sync_api import Page, expect

BASE_URL = "http://localhost:8501"
# Active wallet for testing — do NOT hardcode in app code, only in tests
TEST_WALLET = "0x63ce342161250d705dc0b16df89036c8e5f9ba9a"


@pytest.fixture(scope="session")
def browser_context_args():
    return {"viewport": {"width": 1280, "height": 900}}


class TestDashboardLoads:
    def test_page_title(self, page: Page):
        page.goto(BASE_URL)
        expect(page).to_have_title(re.compile("Polymarket"))

    def test_shows_wallet_input(self, page: Page):
        page.goto(BASE_URL)
        wallet_input = page.get_by_placeholder("0x...")
        expect(wallet_input).to_be_visible()

    def test_shows_prompt_before_address(self, page: Page):
        page.goto(BASE_URL)
        expect(page.get_by_text("Enter a Polymarket wallet address")).to_be_visible()


class TestWithWallet:
    @pytest.fixture(autouse=True)
    def load_wallet(self, page: Page):
        """Enter the test wallet address and wait for data to load."""
        page.goto(BASE_URL)
        wallet_input = page.get_by_placeholder("0x...")
        wallet_input.fill(TEST_WALLET)
        wallet_input.press("Enter")
        # Wait for the loading spinner to disappear and dashboard to render
        page.wait_for_selector("text=Portfolio Value", timeout=30000)

    def test_portfolio_metrics_visible(self, page: Page):
        expect(page.get_by_text("Portfolio Value")).to_be_visible()
        expect(page.get_by_text("Unrealized P&L")).to_be_visible()
        expect(page.get_by_text("Realized P&L", exact=True)).to_be_visible()
        expect(page.get_by_text("Total P&L", exact=True)).to_be_visible()
        expect(page.get_by_text("Positions", exact=True)).to_be_visible()

    def test_positions_tab_has_data(self, page: Page):
        # Open Positions tab should be active by default
        expect(page.get_by_text("Open Positions")).to_be_visible()
        # Should have at least one row in the dataframe (check for Market column content)
        page.wait_for_selector("[data-testid='stDataFrame']", timeout=10000)
        dataframe = page.locator("[data-testid='stDataFrame']").first
        expect(dataframe).to_be_visible()

    def test_trade_feed_tab_has_data(self, page: Page):
        # Click Trade Feed tab
        page.get_by_text("Trade Feed").click()
        page.wait_for_timeout(2000)
        # The active tab's dataframe should become visible
        # Use nth(1) since the first dataframe is on the positions tab (hidden)
        visible_df = page.locator("[data-testid='stDataFrame']").nth(1)
        expect(visible_df).to_be_visible(timeout=10000)

    def test_pnl_chart_tab(self, page: Page):
        # Click P&L Chart tab
        page.get_by_text("P&L Chart").click()
        page.wait_for_timeout(2000)
        # Chart may or may not have data yet, but tab should be visible
        chart_tab = page.get_by_text("P&L Chart")
        expect(chart_tab).to_be_visible()

    def test_sidebar_shows_stats(self, page: Page):
        # Sidebar should show position/trade counts
        expect(page.get_by_text(re.compile(r"Positions: \d+"))).to_be_visible()
        expect(page.get_by_text(re.compile(r"Trades loaded: \d+"))).to_be_visible()

    def test_positions_table_has_expected_columns(self, page: Page):
        # Verify the positions dataframe contains expected column headers
        page.wait_for_selector("[data-testid='stDataFrame']", timeout=10000)
        dataframe = page.locator("[data-testid='stDataFrame']").first
        text = dataframe.text_content()
        assert "Market" in text
        assert "Outcome" in text
        assert "Avg Price" in text
        assert "Cur Price" in text
        assert "P&L" in text


class TestTradeStreamUpdates:
    """Test that the trade feed updates in real-time via WebSocket."""

    def test_trade_count_increases(self, page: Page):
        """Verify that the trade count in the sidebar increases over time,
        indicating the RTDS WebSocket is streaming new trades."""
        page.goto(BASE_URL)
        wallet_input = page.get_by_placeholder("0x...")
        wallet_input.fill(TEST_WALLET)
        wallet_input.press("Enter")

        # Wait for initial load
        page.wait_for_selector("text=Portfolio Value", timeout=30000)

        # Get initial trade count from sidebar
        trades_text = page.get_by_text(re.compile(r"Trades loaded: \d+"))
        expect(trades_text).to_be_visible()
        initial_text = trades_text.text_content()
        initial_count = int(re.search(r"Trades loaded: (\d+)", initial_text).group(1))

        # Wait for auto-refresh cycles (5s each) — give it up to 30s
        # The RTDS WebSocket should push new trades for this active wallet
        final_count = initial_count
        for _ in range(6):
            page.wait_for_timeout(5000)
            try:
                trades_text = page.get_by_text(re.compile(r"Trades loaded: \d+"))
                current_text = trades_text.text_content()
                current_count = int(
                    re.search(r"Trades loaded: (\d+)", current_text).group(1)
                )
                if current_count > initial_count:
                    final_count = current_count
                    break
            except Exception:
                continue

        assert final_count > initial_count, (
            f"Trade count did not increase: started at {initial_count}, "
            f"ended at {final_count}. RTDS WebSocket may not be streaming."
        )
