# ============================================================
# backend/websocket/connection_manager.py
# Real-Time Collaboration Whiteboard — WS Connection Manager
# ============================================================

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket

from backend.database import get_database, serialize_doc
from backend.services.canvas_service import get_canvas_elements
from backend.utils.logger import get_logger

logger = get_logger(__name__)


class ConnectionInfo:
    """Wraps a WebSocket with user metadata."""

    def __init__(self, websocket: WebSocket, user_id: str, username: str, avatar_color: str):
        self.websocket = websocket
        self.user_id = user_id
        self.username = username
        self.avatar_color = avatar_color
        self.joined_at = datetime.now(timezone.utc)


class ConnectionManager:
    """
    Track active WebSocket connections per room.
    Manages the lifecycle of connections including canvas sync on join
    and presence broadcasts on join/leave.
    """

    def __init__(self):
        # room_id -> set of ConnectionInfo objects
        self._rooms: Dict[str, Set[ConnectionInfo]] = {}

    def _get_room(self, room_id: str) -> Set[ConnectionInfo]:
        """Get or create the connection set for a room."""
        if room_id not in self._rooms:
            self._rooms[room_id] = set()
        return self._rooms[room_id]

    async def connect(
        self,
        websocket: WebSocket,
        room_id: str,
        user_id: str,
        username: str,
        avatar_color: str,
    ) -> ConnectionInfo:
        """
        Accept a WebSocket connection and register it in a room.

        1. Accept the WebSocket handshake.
        2. Create and store the ConnectionInfo.
        3. Record the session in MongoDB.
        4. Send canvas.sync with the full current canvas state.
        5. Broadcast user.join to all other participants.

        Returns:
            The ConnectionInfo for this connection.
        """
        await websocket.accept()

        conn_info = ConnectionInfo(
            websocket=websocket,
            user_id=user_id,
            username=username,
            avatar_color=avatar_color,
        )
        self._get_room(room_id).add(conn_info)

        # Record session in database
        db = get_database()
        await db["sessions"].update_one(
            {"user_id": user_id, "room_id": room_id},
            {"$set": {
                "user_id": user_id,
                "room_id": room_id,
                "joined_at": datetime.now(timezone.utc),
                "last_active": datetime.now(timezone.utc),
                "cursor_position": {"x": 0.0, "y": 0.0},
            }},
            upsert=True,
        )

        # Send full canvas state to the new joiner
        elements = await get_canvas_elements(room_id)
        sync_message = json.dumps({
            "type": "canvas.sync",
            "payload": {"elements": elements},
            "user_id": "server",
            "room_id": room_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "vector_clock": {},
        })
        await websocket.send_text(sync_message)

        # Send current user list to the new joiner
        users_in_room = self.get_users_in_room(room_id)
        user_list_message = json.dumps({
            "type": "user.list",
            "payload": {"users": users_in_room},
            "user_id": "server",
            "room_id": room_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "vector_clock": {},
        })
        await websocket.send_text(user_list_message)

        # Broadcast user.join to everyone else
        join_message = json.dumps({
            "type": "user.join",
            "payload": {
                "user_id": user_id,
                "username": username,
                "avatar_color": avatar_color,
            },
            "user_id": user_id,
            "room_id": room_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "vector_clock": {},
        })
        await self.broadcast_to_room(room_id, join_message, exclude_user=user_id)

        logger.info(f"User {username} ({user_id}) connected to room {room_id}")
        return conn_info

    async def disconnect(self, conn_info: ConnectionInfo, room_id: str) -> None:
        """
        Remove a connection from a room and broadcast user.leave.

        1. Remove from the room's connection set.
        2. Remove session from MongoDB.
        3. Broadcast user.leave to remaining participants.
        """
        room = self._get_room(room_id)
        room.discard(conn_info)

        # Clean up empty rooms
        if not room:
            del self._rooms[room_id]

        # Remove session
        db = get_database()
        await db["sessions"].delete_one(
            {"user_id": conn_info.user_id, "room_id": room_id}
        )

        # Broadcast user.leave
        leave_message = json.dumps({
            "type": "user.leave",
            "payload": {
                "user_id": conn_info.user_id,
                "username": conn_info.username,
            },
            "user_id": conn_info.user_id,
            "room_id": room_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "vector_clock": {},
        })
        await self.broadcast_to_room(room_id, leave_message, exclude_user=conn_info.user_id)

        logger.info(f"User {conn_info.username} ({conn_info.user_id}) disconnected from room {room_id}")

    async def broadcast_to_room(
        self,
        room_id: str,
        message: str,
        exclude_user: Optional[str] = None,
    ) -> None:
        """
        Broadcast a JSON message to all connections in a room.

        Args:
            room_id: Target room.
            message: JSON string to send.
            exclude_user: Optional user_id to exclude (the sender).
        """
        room = self._get_room(room_id)
        stale_connections: List[ConnectionInfo] = []

        for conn_info in room:
            if exclude_user and conn_info.user_id == exclude_user:
                continue
            try:
                await conn_info.websocket.send_text(message)
            except Exception as e:
                logger.warning(f"Failed to send to {conn_info.username}: {e}")
                stale_connections.append(conn_info)

        # Clean up stale connections
        for stale in stale_connections:
            room.discard(stale)

    def get_users_in_room(self, room_id: str) -> List[Dict[str, Any]]:
        """
        Get a list of all users currently connected to a room.

        Returns:
            List of user info dicts.
        """
        room = self._get_room(room_id)
        return [
            {
                "user_id": conn.user_id,
                "username": conn.username,
                "avatar_color": conn.avatar_color,
                "joined_at": conn.joined_at.isoformat(),
            }
            for conn in room
        ]

    def get_connection_count(self, room_id: str) -> int:
        """Return the number of active connections in a room."""
        return len(self._get_room(room_id))


# ── Singleton instance ───────────────────────────────────────
manager = ConnectionManager()
