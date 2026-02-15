import json
import logging
import queue
import ssl
import threading
import time
from typing import Optional

import certifi
from websocket import WebSocketApp

from src.config import RTDS_WSS_URL
from src.models import ActivityEvent, Trade

logger = logging.getLogger(__name__)


class ActivitySocket:
    """Connects to the RTDS WebSocket (wss://ws-live-data.polymarket.com)
    and subscribes to the activity topic to receive real-time trade events.
    Filters events by target wallet address."""

    def __init__(self, activity_queue: queue.Queue, target_address: str = ""):
        self.activity_queue = activity_queue
        self._target_address = target_address.lower()
        self.ws: Optional[WebSocketApp] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def set_target_address(self, address: str) -> None:
        self._target_address = address.lower()

    def start(self) -> None:
        if self._running:
            self.stop()

        self._running = True
        self.ws = WebSocketApp(
            RTDS_WSS_URL,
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
                logger.exception("RTDS WebSocket run_forever error")
            if self._running:
                logger.info(f"RTDS reconnecting in {backoff}s...")
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)

    def stop(self) -> None:
        self._running = False
        if self.ws:
            self.ws.close()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    def _on_open(self, ws) -> None:
        logger.info("RTDS WebSocket connected")
        msg = self.build_subscription_message()
        ws.send(msg)

    def _on_message(self, ws, message: str) -> None:
        event = self.parse_activity_message(message)
        if event is not None:
            self.activity_queue.put(event)

    def _on_error(self, ws, error) -> None:
        logger.error(f"RTDS WebSocket error: {error}")

    def _on_close(self, ws, close_status, close_msg) -> None:
        logger.info(f"RTDS WebSocket closed: {close_status} {close_msg}")

    @staticmethod
    def build_subscription_message() -> str:
        return json.dumps({
            "action": "subscribe",
            "subscriptions": [{"topic": "activity", "type": "*"}],
        })

    def parse_activity_message(self, raw: str) -> Optional[ActivityEvent]:
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None

        if data.get("topic") != "activity":
            return None

        payload = data.get("payload")
        if not payload:
            return None

        user = str(payload.get("user", "")).lower()
        proxy_wallet = str(payload.get("proxyWallet", "")).lower()

        if self._target_address and self._target_address not in (user, proxy_wallet):
            return None

        try:
            return ActivityEvent(
                user=payload.get("user", ""),
                proxy_wallet=payload.get("proxyWallet", ""),
                asset=payload["asset"],
                condition_id=payload["conditionId"],
                side=payload["side"],
                size=float(payload["size"]),
                usdc_size=float(payload.get("usdcSize", 0)),
                price=float(payload["price"]),
                timestamp=int(payload["timestamp"]),
                title=payload.get("title", ""),
                outcome=payload.get("outcome", ""),
                slug=payload.get("slug", ""),
                event_slug=payload.get("eventSlug", ""),
                transaction_hash=payload.get("transactionHash", ""),
            )
        except (KeyError, ValueError, TypeError):
            return None

    @staticmethod
    def activity_to_trade(event: ActivityEvent) -> Trade:
        return Trade(
            side=event.side,
            asset=event.asset,
            condition_id=event.condition_id,
            size=event.size,
            price=event.price,
            timestamp=event.timestamp,
            title=event.title,
            outcome=event.outcome,
            transaction_hash=event.transaction_hash,
            slug=event.slug,
            event_slug=event.event_slug,
        )
