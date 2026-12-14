"""ConnectionHub: adaptador de IEventPublisher que difunde eventos a todos los WebSockets."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

from domain.ports import IEventPublisher

logger = logging.getLogger(__name__)


class ConnectionHub(IEventPublisher):
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._clients.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(websocket)

    async def publish(self, event: dict[str, Any]) -> None:
        if not self._clients:
            return
        text = json.dumps(event, default=str)
        async with self._lock:
            clients = list(self._clients)
        results = await asyncio.gather(*(client.send_text(text) for client in clients), return_exceptions=True)
        for client, result in zip(clients, results, strict=True):
            if isinstance(result, Exception):
                logger.debug("Cliente WebSocket caído: %s", result)
                await self.disconnect(client)
