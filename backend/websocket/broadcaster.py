# ============================================================
# backend/websocket/broadcaster.py
# Real-Time Collaboration Whiteboard — Message Broadcaster
# ============================================================

import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.websocket.connection_manager import manager
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def broadcast_draw_event(
    room_id: str,
    event_type: str,
    payload: Dict[str, Any],
    user_id: str,
    vector_clock: Dict[str, int],
    exclude_sender: bool = True,
) -> None:
    """
    Broadcast a draw event to all participants in a room.

    Args:
        room_id: Target room.
        event_type: Event type string (e.g., "draw.add", "draw.update").
        payload: Event payload data.
        user_id: The user who triggered the event.
        vector_clock: Current vector clock state.
        exclude_sender: If True, don't send back to the originating user.
    """
    message = json.dumps({
        "type": event_type,
        "payload": payload,
        "user_id": user_id,
        "room_id": room_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "vector_clock": vector_clock,
    })

    exclude_user = user_id if exclude_sender else None
    await manager.broadcast_to_room(room_id, message, exclude_user=exclude_user)
    logger.debug(f"Broadcast {event_type} in room {room_id} (exclude_sender={exclude_sender})")


async def broadcast_cursor_move(
    room_id: str,
    user_id: str,
    username: str,
    avatar_color: str,
    x: float,
    y: float,
) -> None:
    """
    Broadcast a cursor position update to all other participants.

    Args:
        room_id: Target room.
        user_id: Moving user's ID.
        username: Moving user's display name.
        avatar_color: Moving user's cursor color.
        x: Cursor X coordinate on canvas.
        y: Cursor Y coordinate on canvas.
    """
    message = json.dumps({
        "type": "cursor.move",
        "payload": {
            "user_id": user_id,
            "username": username,
            "avatar_color": avatar_color,
            "x": x,
            "y": y,
        },
        "user_id": user_id,
        "room_id": room_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "vector_clock": {},
    })

    await manager.broadcast_to_room(room_id, message, exclude_user=user_id)


async def broadcast_undo_redo(
    room_id: str,
    event_type: str,
    user_id: str,
    event_data: Optional[Dict[str, Any]],
) -> None:
    """
    Broadcast an undo or redo result to all participants.

    Args:
        room_id: Target room.
        event_type: "undo" or "redo".
        user_id: The user who performed the undo/redo.
        event_data: The inverse/redo event that was created.
    """
    message = json.dumps({
        "type": event_type,
        "payload": event_data or {},
        "user_id": user_id,
        "room_id": room_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "vector_clock": {},
    })

    await manager.broadcast_to_room(room_id, message, exclude_user=None)
    logger.debug(f"Broadcast {event_type} by {user_id} in room {room_id}")


async def send_canvas_sync(room_id: str) -> None:
    """
    Request all clients in a room to sync their canvas state.
    Used during periodic snapshots.
    """
    message = json.dumps({
        "type": "canvas.snapshot",
        "payload": {},
        "user_id": "server",
        "room_id": room_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "vector_clock": {},
    })

    await manager.broadcast_to_room(room_id, message, exclude_user=None)
    logger.debug(f"Canvas snapshot requested for room {room_id}")
