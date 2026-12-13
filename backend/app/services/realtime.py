"""WebSocket connection manager used to push new logs/alerts to dashboards in real time."""
import asyncio
import logging
from typing import Optional, Set

from fastapi import WebSocket

logger = logging.getLogger("lagg.realtime")


class ConnectionManager:
    def __init__(self):
        self.connections: Set[WebSocket] = set()
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.add(ws)

    def disconnect(self, ws: WebSocket):
        self.connections.discard(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in list(self.connections):
            try:
                await ws.send_json(message)
            except Exception:  # client went away
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def broadcast_threadsafe(self, message: dict):
        """Called from normal (sync) endpoints that run in a worker thread."""
        if not self.connections or self.loop is None or self.loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(message), self.loop)
        except Exception:  # never let a broadcast problem break ingestion
            logger.exception("broadcast failed")


manager = ConnectionManager()
