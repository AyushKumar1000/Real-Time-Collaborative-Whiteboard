# ============================================================
# backend/services/event_service.py
# Real-Time Collaboration Whiteboard — Event Sourcing Service
# ============================================================

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.database import get_database, serialize_doc
from backend.utils.helpers import generate_uuid
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def get_next_sequence_number(room_id: str) -> int:
    """
    Get the next monotonically increasing sequence number for a room.

    Returns:
        The next sequence number (1-based).
    """
    db = get_database()
    last_event = await db["draw_events"].find_one(
        {"room_id": room_id},
        sort=[("sequence_number", -1)],
    )
    if last_event:
        return last_event["sequence_number"] + 1
    return 1


async def append_event(
    room_id: str,
    event_id: str,
    operation: str,
    element_id: str,
    payload: Dict[str, Any],
    user_id: str,
    vector_clock: Dict[str, int],
) -> Dict[str, Any]:
    """
    Append a draw event to the event log.

    Args:
        room_id: Room the event belongs to.
        event_id: Unique event identifier.
        operation: One of "add", "update", "delete", "clear".
        element_id: The canvas element this event affects.
        payload: Full element data at time of event.
        user_id: The user who triggered the event.
        vector_clock: Current vector clock state.

    Returns:
        The stored event document (serialized).
    """
    db = get_database()
    sequence_number = await get_next_sequence_number(room_id)

    event_doc = {
        "room_id": room_id,
        "event_id": event_id or generate_uuid(),
        "operation": operation,
        "element_id": element_id,
        "payload": payload,
        "user_id": user_id,
        "timestamp": datetime.now(timezone.utc),
        "sequence_number": sequence_number,
        "vector_clock": vector_clock,
    }

    result = await db["draw_events"].insert_one(event_doc)
    stored = await db["draw_events"].find_one({"_id": result.inserted_id})
    logger.debug(f"Event appended: seq={sequence_number} op={operation} in room {room_id}")
    return serialize_doc(stored)


async def get_events_for_room(
    room_id: str,
    since_sequence: int = 0,
    limit: int = 1000,
) -> List[Dict[str, Any]]:
    """
    Retrieve draw events for a room starting from a given sequence number.

    Args:
        room_id: Room to query.
        since_sequence: Only return events with sequence_number > this value.
        limit: Maximum number of events to return.

    Returns:
        List of serialized event documents, ordered by sequence_number ascending.
    """
    db = get_database()
    cursor = db["draw_events"].find(
        {"room_id": room_id, "sequence_number": {"$gt": since_sequence}},
    ).sort("sequence_number", 1).limit(limit)

    events = []
    async for event in cursor:
        events.append(serialize_doc(event))
    return events


async def get_events_by_user(
    room_id: str,
    user_id: str,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """
    Retrieve draw events by a specific user in a room (most recent first).
    Used for per-user undo.

    Returns:
        List of serialized event documents, ordered by sequence_number descending.
    """
    db = get_database()
    cursor = db["draw_events"].find(
        {"room_id": room_id, "user_id": user_id},
    ).sort("sequence_number", -1).limit(limit)

    events = []
    async for event in cursor:
        events.append(serialize_doc(event))
    return events


async def get_last_user_event(
    room_id: str,
    user_id: str,
    exclude_operations: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Get the most recent event by a specific user in a room.
    Optionally exclude certain operations (e.g., for undo, exclude already-undone events).

    Returns:
        Serialized event document, or None.
    """
    db = get_database()
    query = {"room_id": room_id, "user_id": user_id}

    if exclude_operations:
        query["operation"] = {"$nin": exclude_operations}

    event = await db["draw_events"].find_one(
        query,
        sort=[("sequence_number", -1)],
    )

    if event:
        return serialize_doc(event)
    return None


async def replay_events(room_id: str) -> List[Dict[str, Any]]:
    """
    Replay all events for a room to reconstruct the canvas state.
    Applies events in sequence order to rebuild the element map.

    Returns:
        List of active element states (non-deleted).
    """
    db = get_database()
    cursor = db["draw_events"].find(
        {"room_id": room_id},
    ).sort("sequence_number", 1)

    elements: Dict[str, Dict[str, Any]] = {}

    async for event in cursor:
        operation = event["operation"]
        element_id = event.get("element_id", "")

        if operation == "add":
            elements[element_id] = {
                "element_id": element_id,
                "type": event["payload"].get("type", "freehand"),
                "data": event["payload"].get("data", {}),
                "created_by": str(event["user_id"]),
                "vector_clock": event.get("vector_clock", {}),
                "is_deleted": False,
            }

        elif operation == "update":
            if element_id in elements:
                elements[element_id]["data"] = event["payload"].get("data", elements[element_id].get("data", {}))
                elements[element_id]["vector_clock"] = event.get("vector_clock", {})

        elif operation == "delete":
            if element_id in elements:
                elements[element_id]["is_deleted"] = True

        elif operation == "clear":
            for eid in elements:
                elements[eid]["is_deleted"] = True

    # Return only active elements
    active = [elem for elem in elements.values() if not elem.get("is_deleted", False)]
    return active


async def handle_undo(room_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Undo the last operation by a specific user.

    Finds the user's most recent add/update/delete event and creates
    an inverse event to reverse it.

    Returns:
        The inverse event document if undo was performed, else None.
    """
    last_event = await get_last_user_event(room_id, user_id)
    if last_event is None:
        return None

    operation = last_event["operation"]
    element_id = last_event.get("element_id", "")
    inverse_event = None

    if operation == "add":
        # Undo add → soft delete
        inverse_event = await append_event(
            room_id=room_id,
            event_id=generate_uuid(),
            operation="delete",
            element_id=element_id,
            payload=last_event.get("payload", {}),
            user_id=user_id,
            vector_clock=last_event.get("vector_clock", {}),
        )

    elif operation == "delete":
        # Undo delete → re-add
        inverse_event = await append_event(
            room_id=room_id,
            event_id=generate_uuid(),
            operation="add",
            element_id=element_id,
            payload=last_event.get("payload", {}),
            user_id=user_id,
            vector_clock=last_event.get("vector_clock", {}),
        )

    elif operation == "update":
        # Undo update → get previous state from events
        db = get_database()
        previous_events = await db["draw_events"].find(
            {
                "room_id": room_id,
                "element_id": element_id,
                "sequence_number": {"$lt": last_event["sequence_number"]},
            },
        ).sort("sequence_number", -1).limit(1).to_list(1)

        if previous_events:
            prev = previous_events[0]
            inverse_event = await append_event(
                room_id=room_id,
                event_id=generate_uuid(),
                operation="update",
                element_id=element_id,
                payload=serialize_doc(prev).get("payload", {}),
                user_id=user_id,
                vector_clock=last_event.get("vector_clock", {}),
            )

    return inverse_event


async def handle_redo(room_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Redo the last undone operation by a specific user.

    Looks for the most recent inverse event (created by undo) and
    re-applies the original operation.

    Returns:
        The redo event document if redo was performed, else None.
    """
    # Find the last event by this user — if it was an undo-generated inverse,
    # re-apply the original operation
    last_event = await get_last_user_event(room_id, user_id)
    if last_event is None:
        return None

    element_id = last_event.get("element_id", "")
    operation = last_event["operation"]

    # The redo reverses the last undo:
    # If last was delete (undo of add) → redo = add
    # If last was add (undo of delete) → redo = delete
    # If last was update (undo of update) → redo = update with previous payload

    redo_event = None

    if operation == "delete":
        redo_event = await append_event(
            room_id=room_id,
            event_id=generate_uuid(),
            operation="add",
            element_id=element_id,
            payload=last_event.get("payload", {}),
            user_id=user_id,
            vector_clock=last_event.get("vector_clock", {}),
        )

    elif operation == "add":
        redo_event = await append_event(
            room_id=room_id,
            event_id=generate_uuid(),
            operation="delete",
            element_id=element_id,
            payload=last_event.get("payload", {}),
            user_id=user_id,
            vector_clock=last_event.get("vector_clock", {}),
        )

    elif operation == "update":
        # Get the event before the undo to find the original state
        db = get_database()
        earlier_events = await db["draw_events"].find(
            {
                "room_id": room_id,
                "element_id": element_id,
                "sequence_number": {"$lt": last_event["sequence_number"]},
                "user_id": user_id,
            },
        ).sort("sequence_number", -1).limit(2).to_list(2)

        if len(earlier_events) >= 2:
            original = serialize_doc(earlier_events[1])
            redo_event = await append_event(
                room_id=room_id,
                event_id=generate_uuid(),
                operation="update",
                element_id=element_id,
                payload=original.get("payload", {}),
                user_id=user_id,
                vector_clock=last_event.get("vector_clock", {}),
            )

    return redo_event
