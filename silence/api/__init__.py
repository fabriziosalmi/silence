"""FastAPI server for Silence.

Provides REST and WebSocket endpoints for query execution.
"""

from .server import create_app, QueryRequest, QueryResponse
from .websocket import WebSocketManager

__all__ = ["create_app", "QueryRequest", "QueryResponse", "WebSocketManager"]
