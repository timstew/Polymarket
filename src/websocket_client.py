import json
import logging
import queue
import ssl
import threading
import time
from typing import Optional

import certifi
from websocket import WebSocketApp

from src.config import CLOB_WSS_URL
from src.models import PriceUpdate

logger = logging.getLogger(__name__)


class MarketPriceSocket:
    def __init__(self, price_queue: queue.Queue):
        self.price_queue = price_queue
        self.ws: Optional[WebSocketApp] = None
        self._thread: Optional[threading.Thread] = None
        self._ping_thread: Optional[threading.Thread] = None
        self._subscribed_assets: set[str] = set()
        self._running = False

    def start(self, asset_ids: list[str]) -> None:
        if self._running:
            self.stop()

        self._subscribed_assets = set(asset_ids)
        self._running = True

        self.ws = WebSocketApp(
            CLOB_WSS_URL,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )

        self._thread = threading.Thread(target=self._run_ws, daemon=True)
        self._thread.start()

    def _run_ws(self) -> None:
        backoff = 1
        sslopt = {"context": ssl.create_default_context(cafile=certifi.where())}
        while self._running:
            try:
                self.ws.run_forever(sslopt=sslopt)
            except Exception:
                logger.exception("WebSocket run_forever error")
            if self._running:
                logger.info(f"Reconnecting in {backoff}s...")
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)

    def stop(self) -> None:
        self._running = False
        if self.ws:
            self.ws.close()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    def _on_open(self, ws) -> None:
        logger.info("WebSocket connected")
        if self._subscribed_assets:
            msg = self.build_subscription_message(list(self._subscribed_assets))
            ws.send(msg)

        self._ping_thread = threading.Thread(target=self._ping_loop, daemon=True)
        self._ping_thread.start()

    def _on_message(self, ws, message: str) -> None:
        update = self.parse_message(message)
        if update is not None:
            self.price_queue.put(update)

    def _on_error(self, ws, error) -> None:
        logger.error(f"WebSocket error: {error}")

    def _on_close(self, ws, close_status, close_msg) -> None:
        logger.info(f"WebSocket closed: {close_status} {close_msg}")

    def _ping_loop(self) -> None:
        while self._running and self.ws and self.ws.sock and self.ws.sock.connected:
            try:
                self.ws.send("PING")
            except Exception:
                break
            time.sleep(10)

    def update_subscriptions(self, new_asset_ids: list[str]) -> None:
        to_sub, to_unsub = self.compute_subscription_diff(new_asset_ids)

        if to_sub and self.ws and self.ws.sock and self.ws.sock.connected:
            msg = self.build_dynamic_message("subscribe", list(to_sub))
            self.ws.send(msg)

        if to_unsub and self.ws and self.ws.sock and self.ws.sock.connected:
            msg = self.build_dynamic_message("unsubscribe", list(to_unsub))
            self.ws.send(msg)

        self._subscribed_assets = set(new_asset_ids)

    def compute_subscription_diff(
        self, new_asset_ids: list[str]
    ) -> tuple[set[str], set[str]]:
        new_set = set(new_asset_ids)
        to_subscribe = new_set - self._subscribed_assets
        to_unsubscribe = self._subscribed_assets - new_set
        return to_subscribe, to_unsubscribe

    @staticmethod
    def build_subscription_message(asset_ids: list[str]) -> str:
        return json.dumps({"type": "market", "assets_ids": asset_ids})

    @staticmethod
    def build_dynamic_message(operation: str, asset_ids: list[str]) -> str:
        return json.dumps({"operation": operation, "assets_ids": asset_ids})

    @staticmethod
    def parse_message(raw: str) -> Optional[PriceUpdate]:
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None

        if data.get("event_type") != "last_trade_price":
            return None

        try:
            return PriceUpdate(
                asset_id=data["asset_id"],
                price=float(data["price"]),
                timestamp=data["timestamp"],
            )
        except (KeyError, ValueError, TypeError):
            return None
