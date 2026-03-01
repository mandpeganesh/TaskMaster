import json
import uuid

from fastapi import WebSocket


class ConnectionManager:
    """Manages WebSocket connections per user for real-time notifications."""

    def __init__(self) -> None:
        # Map user_id -> list of active WebSocket connections
        self._connections: dict[uuid.UUID, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: uuid.UUID) -> None:
        """Accept a WebSocket connection and register it for a user."""
        await websocket.accept()
        if user_id not in self._connections:
            self._connections[user_id] = []
        self._connections[user_id].append(websocket)

    def disconnect(self, websocket: WebSocket, user_id: uuid.UUID) -> None:
        """Remove a WebSocket connection for a user."""
        if user_id in self._connections:
            self._connections[user_id] = [
                ws for ws in self._connections[user_id] if ws is not websocket
            ]
            if not self._connections[user_id]:
                del self._connections[user_id]

    async def send_to_user(self, user_id: uuid.UUID, data: dict) -> None:
        """Send a JSON message to all active connections of a user."""
        if user_id in self._connections:
            message = json.dumps(data, default=str)
            dead_connections = []
            for ws in self._connections[user_id]:
                try:
                    await ws.send_text(message)
                except Exception:
                    dead_connections.append(ws)
            # Clean up dead connections
            for ws in dead_connections:
                self.disconnect(ws, user_id)

    async def broadcast(self, data: dict) -> None:
        """Send a JSON message to all connected users."""
        message = json.dumps(data, default=str)
        for user_id in list(self._connections.keys()):
            dead_connections = []
            for ws in self._connections[user_id]:
                try:
                    await ws.send_text(message)
                except Exception:
                    dead_connections.append(ws)
            for ws in dead_connections:
                self.disconnect(ws, user_id)

    def is_connected(self, user_id: uuid.UUID) -> bool:
        """Check if a user has any active WebSocket connections."""
        return user_id in self._connections and len(self._connections[user_id]) > 0


# Global singleton instance
manager = ConnectionManager()
