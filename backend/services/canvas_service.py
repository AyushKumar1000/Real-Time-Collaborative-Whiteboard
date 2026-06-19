# ============================================================
# backend/services/canvas_service.py
# Real-Time Collaboration Whiteboard — Canvas State Management
# ============================================================

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.database import get_database, serialize_doc
from backend.models.canvas_element import CanvasElement, CanvasElementCreate
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def get_canvas_elements(room_id: str) -> List[Dict[str, Any]]:
    """
    Load all active (non-deleted) canvas elements for a room.

    Returns:
        List of serialized canvas element documents.
    """
    db = get_database()
    cursor = db["canvas_elements"].find(
        {"room_id": room_id, "is_deleted": False}
    ).sort("created_at", 1)

    elements = []
    async for element in cursor:
        elements.append(serialize_doc(element))
    return elements


async def get_all_canvas_elements(room_id: str) -> List[Dict[str, Any]]:
    """
    Load ALL canvas elements for a room (including soft-deleted).
    Used for export and undo support.
    """
    db = get_database()
    cursor = db["canvas_elements"].find(
        {"room_id": room_id}
    ).sort("created_at", 1)

    elements = []
    async for element in cursor:
        elements.append(serialize_doc(element))
    return elements


async def get_element_by_id(room_id: str, element_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a single canvas element by its element_id within a room."""
    db = get_database()
    element = await db["canvas_elements"].find_one(
        {"room_id": room_id, "element_id": element_id}
    )
    if element:
        return serialize_doc(element)
    return None


async def add_element(
    room_id: str,
    element_data: CanvasElementCreate,
    user_id: str,
) -> Dict[str, Any]:
    """
    Add a new canvas element to a room.

    Args:
        room_id: The room to add the element to.
        element_data: Validated element creation data.
        user_id: The ID of the user who created the element.

    Returns:
        The created element document (serialized).
    """
    db = get_database()
    collection = db["canvas_elements"]

    element = CanvasElement(
        room_id=room_id,
        element_id=element_data.element_id,
        type=element_data.type,
        data=element_data.data,
        created_by=user_id,
        vector_clock=element_data.vector_clock,
    )

    element_dict = element.model_dump()
    # Convert enum to string for MongoDB
    element_dict["type"] = element_dict["type"].value if hasattr(element_dict["type"], "value") else element_dict["type"]

    result = await collection.insert_one(element_dict)
    created = await collection.find_one({"_id": result.inserted_id})
    logger.debug(f"Element added: {element_data.element_id} in room {room_id}")
    return serialize_doc(created)


async def update_element(
    room_id: str,
    element_id: str,
    data: Dict[str, Any],
    vector_clock: Dict[str, int],
) -> Optional[Dict[str, Any]]:
    """
    Update an existing canvas element's data and vector clock.

    Returns:
        The updated element document, or None if not found.
    """
    db = get_database()
    collection = db["canvas_elements"]

    update_fields = {
        "data": data,
        "vector_clock": vector_clock,
        "updated_at": datetime.now(timezone.utc),
    }

    result = await collection.find_one_and_update(
        {"room_id": room_id, "element_id": element_id},
        {"$set": update_fields},
        return_document=True,
    )

    if result:
        logger.debug(f"Element updated: {element_id} in room {room_id}")
        return serialize_doc(result)
    return None


async def soft_delete_element(room_id: str, element_id: str) -> Optional[Dict[str, Any]]:
    """
    Soft-delete a canvas element (set is_deleted=True for undo support).

    Returns:
        The updated element document, or None if not found.
    """
    db = get_database()
    collection = db["canvas_elements"]

    result = await collection.find_one_and_update(
        {"room_id": room_id, "element_id": element_id},
        {"$set": {"is_deleted": True, "updated_at": datetime.now(timezone.utc)}},
        return_document=True,
    )

    if result:
        logger.debug(f"Element soft-deleted: {element_id} in room {room_id}")
        return serialize_doc(result)
    return None


async def restore_element(room_id: str, element_id: str) -> Optional[Dict[str, Any]]:
    """
    Restore a soft-deleted element (set is_deleted=False for redo support).

    Returns:
        The restored element document, or None if not found.
    """
    db = get_database()
    collection = db["canvas_elements"]

    result = await collection.find_one_and_update(
        {"room_id": room_id, "element_id": element_id},
        {"$set": {"is_deleted": False, "updated_at": datetime.now(timezone.utc)}},
        return_document=True,
    )

    if result:
        logger.debug(f"Element restored: {element_id} in room {room_id}")
        return serialize_doc(result)
    return None


async def clear_canvas(room_id: str) -> int:
    """
    Soft-delete ALL elements in a room (clear board).

    Returns:
        Number of elements soft-deleted.
    """
    db = get_database()
    result = await db["canvas_elements"].update_many(
        {"room_id": room_id, "is_deleted": False},
        {"$set": {"is_deleted": True, "updated_at": datetime.now(timezone.utc)}},
    )
    logger.info(f"Canvas cleared in room {room_id}: {result.modified_count} elements")
    return result.modified_count


async def save_snapshot(room_id: str, elements: List[Dict[str, Any]]) -> int:
    """
    Bulk upsert canvas elements from a client snapshot.

    This replaces the current canvas state with the provided elements,
    used during periodic auto-save.

    Returns:
        Number of elements processed.
    """
    db = get_database()
    collection = db["canvas_elements"]
    count = 0

    for element in elements:
        element_id = element.get("element_id")
        if not element_id:
            continue

        await collection.update_one(
            {"room_id": room_id, "element_id": element_id},
            {"$set": {
                "room_id": room_id,
                "element_id": element_id,
                "type": element.get("type", "freehand"),
                "data": element.get("data", {}),
                "created_by": element.get("created_by", ""),
                "updated_at": datetime.now(timezone.utc),
                "is_deleted": element.get("is_deleted", False),
                "vector_clock": element.get("vector_clock", {}),
            }},
            upsert=True,
        )
        count += 1

    logger.info(f"Snapshot saved for room {room_id}: {count} elements")
    return count
