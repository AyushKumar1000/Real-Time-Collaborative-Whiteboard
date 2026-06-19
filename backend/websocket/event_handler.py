# ============================================================
# backend/websocket/event_handler.py
# Real-Time Collaboration Whiteboard — WS Event Router
# ============================================================

import json
from datetime import datetime, timezone
from typing import Any, Dict

from backend.database import get_database
from backend.models.canvas_element import CanvasElementCreate, ElementType
from backend.services.canvas_service import (
    add_element,
    clear_canvas,
    get_element_by_id,
    restore_element,
    soft_delete_element,
    update_element,
)
from backend.services.crdt_service import increment_clock, merge_clocks, merge_elements
from backend.services.event_service import append_event, handle_redo, handle_undo
from backend.utils.helpers import generate_uuid
from backend.utils.logger import get_logger
from backend.websocket.broadcaster import (
    broadcast_cursor_move,
    broadcast_draw_event,
    broadcast_undo_redo,
)

logger = get_logger(__name__)


async def handle_ws_event(
    data: Dict[str, Any],
    user_id: str,
    username: str,
    avatar_color: str,
    room_id: str,
) -> None:
    """
    Route an incoming WebSocket event to the appropriate handler.

    Args:
        data: Parsed JSON message from the client.
        user_id: Authenticated user's ID.
        username: Authenticated user's display name.
        avatar_color: User's cursor/avatar color.
        room_id: The room this event belongs to.
    """
    event_type = data.get("type", "")
    payload = data.get("payload", {})
    vector_clock = data.get("vector_clock", {})

    logger.debug(f"WS event: type={event_type} user={username} room={room_id}")

    try:
        if event_type == "draw.add":
            await _handle_draw_add(room_id, user_id, payload, vector_clock)

        elif event_type == "draw.update":
            await _handle_draw_update(room_id, user_id, payload, vector_clock)

        elif event_type == "draw.delete":
            await _handle_draw_delete(room_id, user_id, payload, vector_clock)

        elif event_type == "draw.clear":
            await _handle_draw_clear(room_id, user_id, vector_clock)

        elif event_type == "cursor.move":
            await _handle_cursor_move(room_id, user_id, username, avatar_color, payload)

        elif event_type == "undo":
            await _handle_undo(room_id, user_id)

        elif event_type == "redo":
            await _handle_redo(room_id, user_id)

        elif event_type == "canvas.snapshot":
            await _handle_snapshot(room_id, payload)

        else:
            logger.warning(f"Unknown WS event type: {event_type}")

    except Exception as e:
        logger.error(f"Error handling WS event {event_type}: {e}", exc_info=True)


async def _handle_draw_add(
    room_id: str,
    user_id: str,
    payload: Dict[str, Any],
    vector_clock: Dict[str, int],
) -> None:
    """Handle a draw.add event: add a new element to the canvas."""
    element_id = payload.get("element_id", generate_uuid())
    element_type = payload.get("type", "freehand")
    element_data = payload.get("data", {})

    # Increment vector clock for this user
    updated_clock = increment_clock(vector_clock, user_id)

    # Validate element type
    try:
        etype = ElementType(element_type)
    except ValueError:
        etype = ElementType.FREEHAND

    element_create = CanvasElementCreate(
        element_id=element_id,
        type=etype,
        data=element_data,
        vector_clock=updated_clock,
    )

    # Persist to database
    await add_element(room_id, element_create, user_id)

    # Append to event log
    await append_event(
        room_id=room_id,
        event_id=generate_uuid(),
        operation="add",
        element_id=element_id,
        payload={
            "type": element_type,
            "data": element_data,
            "element_id": element_id,
        },
        user_id=user_id,
        vector_clock=updated_clock,
    )

    # Broadcast to room
    await broadcast_draw_event(
        room_id=room_id,
        event_type="draw.add",
        payload={
            "element_id": element_id,
            "type": element_type,
            "data": element_data,
            "created_by": user_id,
        },
        user_id=user_id,
        vector_clock=updated_clock,
        exclude_sender=True,
    )


async def _handle_draw_update(
    room_id: str,
    user_id: str,
    payload: Dict[str, Any],
    vector_clock: Dict[str, int],
) -> None:
    """Handle a draw.update event: update an existing element with CRDT merge."""
    element_id = payload.get("element_id", "")
    new_data = payload.get("data", {})

    if not element_id:
        logger.warning("draw.update missing element_id")
        return

    # Get current state from DB
    current = await get_element_by_id(room_id, element_id)

    # Increment vector clock
    updated_clock = increment_clock(vector_clock, user_id)

    # CRDT merge
    incoming = {
        "data": new_data,
        "vector_clock": updated_clock,
        "user_id": user_id,
    }
    resolved, should_apply = merge_elements(current, incoming)

    if should_apply:
        merged_clock = resolved.get("vector_clock", updated_clock)

        # Persist update
        await update_element(room_id, element_id, new_data, merged_clock)

        # Append to event log
        await append_event(
            room_id=room_id,
            event_id=generate_uuid(),
            operation="update",
            element_id=element_id,
            payload={"data": new_data, "element_id": element_id},
            user_id=user_id,
            vector_clock=merged_clock,
        )

        # Broadcast
        await broadcast_draw_event(
            room_id=room_id,
            event_type="draw.update",
            payload={
                "element_id": element_id,
                "data": new_data,
            },
            user_id=user_id,
            vector_clock=merged_clock,
            exclude_sender=True,
        )
    else:
        logger.debug(f"CRDT rejected update for element {element_id}")


async def _handle_draw_delete(
    room_id: str,
    user_id: str,
    payload: Dict[str, Any],
    vector_clock: Dict[str, int],
) -> None:
    """Handle a draw.delete event: soft-delete an element."""
    element_id = payload.get("element_id", "")
    if not element_id:
        logger.warning("draw.delete missing element_id")
        return

    updated_clock = increment_clock(vector_clock, user_id)

    # Soft delete
    await soft_delete_element(room_id, element_id)

    # Append to event log
    await append_event(
        room_id=room_id,
        event_id=generate_uuid(),
        operation="delete",
        element_id=element_id,
        payload={"element_id": element_id},
        user_id=user_id,
        vector_clock=updated_clock,
    )

    # Broadcast
    await broadcast_draw_event(
        room_id=room_id,
        event_type="draw.delete",
        payload={"element_id": element_id},
        user_id=user_id,
        vector_clock=updated_clock,
        exclude_sender=True,
    )


async def _handle_draw_clear(
    room_id: str,
    user_id: str,
    vector_clock: Dict[str, int],
) -> None:
    """Handle a draw.clear event: soft-delete all elements in the room."""
    updated_clock = increment_clock(vector_clock, user_id)

    count = await clear_canvas(room_id)

    # Append to event log
    await append_event(
        room_id=room_id,
        event_id=generate_uuid(),
        operation="clear",
        element_id="",
        payload={"cleared_count": count},
        user_id=user_id,
        vector_clock=updated_clock,
    )

    # Broadcast
    await broadcast_draw_event(
        room_id=room_id,
        event_type="draw.clear",
        payload={"cleared_count": count},
        user_id=user_id,
        vector_clock=updated_clock,
        exclude_sender=True,
    )


async def _handle_cursor_move(
    room_id: str,
    user_id: str,
    username: str,
    avatar_color: str,
    payload: Dict[str, Any],
) -> None:
    """Handle cursor.move: update session and broadcast position."""
    x = payload.get("x", 0.0)
    y = payload.get("y", 0.0)

    # Update session in database
    db = get_database()
    await db["sessions"].update_one(
        {"user_id": user_id, "room_id": room_id},
        {"$set": {
            "cursor_position": {"x": x, "y": y},
            "last_active": datetime.now(timezone.utc),
        }},
    )

    # Broadcast cursor position
    await broadcast_cursor_move(room_id, user_id, username, avatar_color, x, y)


async def _handle_undo(room_id: str, user_id: str) -> None:
    """Handle undo: create inverse event for this user's last action."""
    inverse_event = await handle_undo(room_id, user_id)

    if inverse_event:
        # Apply the inverse to canvas state
        operation = inverse_event.get("operation", "")
        element_id = inverse_event.get("element_id", "")

        if operation == "delete":
            await soft_delete_element(room_id, element_id)
        elif operation == "add":
            await restore_element(room_id, element_id)
        elif operation == "update":
            data = inverse_event.get("payload", {}).get("data", {})
            clock = inverse_event.get("vector_clock", {})
            await update_element(room_id, element_id, data, clock)

        await broadcast_undo_redo(room_id, "undo", user_id, inverse_event)


async def _handle_redo(room_id: str, user_id: str) -> None:
    """Handle redo: re-apply the undone action for this user."""
    redo_event = await handle_redo(room_id, user_id)

    if redo_event:
        operation = redo_event.get("operation", "")
        element_id = redo_event.get("element_id", "")

        if operation == "add":
            await restore_element(room_id, element_id)
        elif operation == "delete":
            await soft_delete_element(room_id, element_id)
        elif operation == "update":
            data = redo_event.get("payload", {}).get("data", {})
            clock = redo_event.get("vector_clock", {})
            await update_element(room_id, element_id, data, clock)

        await broadcast_undo_redo(room_id, "redo", user_id, redo_event)


async def _handle_snapshot(room_id: str, payload: Dict[str, Any]) -> None:
    """Handle canvas.snapshot: client submitting their canvas state."""
    from backend.services.canvas_service import save_snapshot

    elements = payload.get("elements", [])
    if elements:
        await save_snapshot(room_id, elements)
        logger.info(f"Snapshot received for room {room_id}: {len(elements)} elements")
