"""WebSocket support for streaming responses."""

import logging
from typing import Any, Dict, Optional, Set, TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import WebSocket

try:
    from fastapi import WebSocketDisconnect
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    WebSocketDisconnect = Exception

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manage WebSocket connections for streaming."""

    def __init__(self):
        """Initialize WebSocket manager."""
        self.active_connections: Set[Any] = set()
        self.connection_metadata: Dict[Any, dict] = {}

    async def connect(self, websocket: Any, client_id: Optional[str] = None):
        """Accept WebSocket connection.

        Args:
            websocket: WebSocket connection
            client_id: Optional client identifier
        """
        await websocket.accept()
        self.active_connections.add(websocket)
        self.connection_metadata[websocket] = {
            "client_id": client_id,
            "connected_at": None,
        }
        logger.info(f"WebSocket connected: {client_id}")

    def disconnect(self, websocket: Any):
        """Remove WebSocket connection.

        Args:
            websocket: WebSocket to disconnect
        """
        self.active_connections.discard(websocket)
        client_id = self.connection_metadata.get(websocket, {}).get("client_id")
        self.connection_metadata.pop(websocket, None)
        logger.info(f"WebSocket disconnected: {client_id}")

    async def send_text(self, websocket: Any, message: str):
        """Send text message to WebSocket.

        Args:
            websocket: Target WebSocket
            message: Text message
        """
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            self.disconnect(websocket)

    async def broadcast(self, message: str):
        """Broadcast message to all connections.

        Args:
            message: Message to broadcast
        """
        for connection in list(self.active_connections):
            await self.send_text(connection, message)

