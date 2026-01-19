import asyncio
import json
import logging
from collections.abc import AsyncIterator

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

logger = logging.getLogger("orderflow.ingestion")


class WebSocketClient:
    """Base WebSocket client with auto-reconnect capability."""

    def __init__(self, url: str, name: str = "ws"):
        self.url = url
        self.name = name
        self._running = False

    async def connect(self) -> None:
        """Signal readiness to connect (actual connection happens in listen)."""
        self._running = True
        logger.info(f"[{self.name}] Ready to connect to {self.url}")

    async def disconnect(self) -> None:
        """Signal to stop listening and disconnect."""
        self._running = False
        logger.info(f"[{self.name}] Disconnect requested")

    async def listen(self) -> AsyncIterator[dict]:
        """
        Async iterator that yields parsed JSON messages.

        Automatically handles reconnection on connection loss with exponential backoff.
        """
        backoff = 1
        max_backoff = 60

        while self._running:
            try:
                async with connect(self.url) as websocket:
                    logger.info(f"[{self.name}] Connected")
                    backoff = 1  # Reset backoff on successful connection

                    async for message in websocket:
                        if not self._running:
                            break

                        try:
                            data = json.loads(message)
                            yield data
                        except json.JSONDecodeError as e:
                            logger.warning(f"[{self.name}] Invalid JSON: {e}")

            except ConnectionClosed as e:
                if self._running:
                    logger.warning(
                        f"[{self.name}] Connection closed (code={e.code}), "
                        f"reconnecting in {backoff}s..."
                    )
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, max_backoff)

            except Exception as e:
                if self._running:
                    logger.error(
                        f"[{self.name}] Connection error: {e}, "
                        f"reconnecting in {backoff}s..."
                    )
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, max_backoff)


class TradeStreamClient(WebSocketClient):
    """Specialized client for trade stream."""

    def __init__(self, url: str):
        super().__init__(url, name="trades")


class OrderBookStreamClient(WebSocketClient):
    """Specialized client for orderbook depth stream."""

    def __init__(self, url: str):
        super().__init__(url, name="orderbook")
