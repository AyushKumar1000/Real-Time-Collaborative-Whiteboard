# ============================================================
# backend/services/room_service.py
# Real-Time Collaboration Whiteboard — Room Business Logic
# ============================================================

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from fastapi import HTTPException

from backend.database import get_database, serialize_doc, to_object_id
from backend.models.room import RoomCreate, RoomInDB, RoomUpdate
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def create_room(room_data: RoomCreate, owner_id: str) -> Dict[str, Any]:
    """
    Create a new room and add the owner as the first member.

    Args:
        room_data: Validated room creation data.
        owner_id: The ObjectId string of the room creator.

    Returns:
        The created room document (serialized).
    """
    db = get_database()
    rooms_collection = db["rooms"]

    room_in_db = RoomInDB(
        name=room_data.name,
        owner_id=owner_id,
        members=[owner_id],
        is_public=room_data.is_public,
    )

    # Ensure unique room_id (retry if collision)
    room_dict = room_in_db.model_dump()
    for attempt in range(5):
        existing = await rooms_collection.find_one({"room_id": room_dict["room_id"]})
        if existing is None:
            break
        from backend.models.room import _generate_room_code
        room_dict["room_id"] = _generate_room_code()
    else:
        raise HTTPException(status_code=500, detail="Failed to generate unique room code")

    result = await rooms_collection.insert_one(room_dict)
    created_room = await rooms_collection.find_one({"_id": result.inserted_id})
    logger.info(f"Room created: {room_dict['room_id']} by user {owner_id}")
    return serialize_doc(created_room)


async def get_room_by_id(room_id: str) -> Optional[Dict[str, Any]]:
    """
    Fetch a room by its short room code or its MongoDB ObjectId.

    Returns:
        Serialized room document, or None if not found.
    """
    db = get_database()
    oid = to_object_id(room_id)
    query = {"$or": [{"room_id": room_id}]}
    if oid is not None:
        query["$or"].append({"_id": oid})
    room = await db["rooms"].find_one(query)
    if room:
        return serialize_doc(room)
    return None


async def get_room_by_object_id(object_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a room by its MongoDB ObjectId string."""
    db = get_database()
    oid = to_object_id(object_id)
    if oid is None:
        return None
    room = await db["rooms"].find_one({"_id": oid})
    if room:
        return serialize_doc(room)
    return None


async def list_rooms_for_user(user_id: str) -> List[Dict[str, Any]]:
    """
    List all rooms where the user is a member.

    Returns:
        List of serialized room documents, sorted by updated_at descending.
    """
    db = get_database()
    cursor = db["rooms"].find({"members": user_id}).sort("updated_at", -1)
    rooms = []
    async for room in cursor:
        rooms.append(serialize_doc(room))
    return rooms


async def list_public_rooms() -> List[Dict[str, Any]]:
    """
    List all public rooms, sorted by most recently updated.

    Returns:
        List of serialized room documents.
    """
    db = get_database()
    cursor = db["rooms"].find({"is_public": True}).sort("updated_at", -1).limit(50)
    rooms = []
    async for room in cursor:
        rooms.append(serialize_doc(room))
    return rooms


async def update_room(room_id: str, update_data: RoomUpdate, user_id: str) -> Dict[str, Any]:
    """
    Update a room's metadata. Only the owner can update.

    Raises:
        HTTPException 404 if room not found.
        HTTPException 403 if user is not the owner.
    """
    db = get_database()
    rooms_collection = db["rooms"]

    oid = to_object_id(room_id)
    query = {"$or": [{"room_id": room_id}]}
    if oid is not None:
        query["$or"].append({"_id": oid})

    room = await rooms_collection.find_one(query)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    if room["owner_id"] != user_id and str(room["owner_id"]) != user_id:
        raise HTTPException(status_code=403, detail="Only the room owner can update the room")

    update_fields = {k: v for k, v in update_data.model_dump().items() if v is not None}
    update_fields["updated_at"] = datetime.now(timezone.utc)

    await rooms_collection.update_one(
        {"_id": room["_id"]},
        {"$set": update_fields},
    )

    updated_room = await rooms_collection.find_one({"_id": room["_id"]})
    logger.info(f"Room updated: {room_id}")
    return serialize_doc(updated_room)


async def delete_room(room_id: str, user_id: str) -> bool:
    """
    Delete a room and all associated canvas elements and events.
    Only the owner can delete.

    Raises:
        HTTPException 404 if room not found.
        HTTPException 403 if user is not the owner.
    """
    db = get_database()
    rooms_collection = db["rooms"]

    oid = to_object_id(room_id)
    query = {"$or": [{"room_id": room_id}]}
    if oid is not None:
        query["$or"].append({"_id": oid})

    room = await rooms_collection.find_one(query)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    if room["owner_id"] != user_id and str(room["owner_id"]) != user_id:
        raise HTTPException(status_code=403, detail="Only the room owner can delete the room")

    actual_room_id = room["room_id"]
    actual_obj_id_str = str(room["_id"])

    # Delete associated data (delete by both potential identifiers for safety)
    await db["canvas_elements"].delete_many({"room_id": {"$in": [actual_room_id, actual_obj_id_str]}})
    await db["draw_events"].delete_many({"room_id": {"$in": [actual_room_id, actual_obj_id_str]}})
    await db["sessions"].delete_many({"room_id": {"$in": [actual_room_id, actual_obj_id_str]}})
    await rooms_collection.delete_one({"_id": room["_id"]})

    logger.info(f"Room deleted: {room_id}")
    return True


async def join_room(room_id: str, user_id: str) -> Dict[str, Any]:
    """
    Add a user to a room's member list.

    Raises:
        HTTPException 404 if room not found.
        HTTPException 403 if room is private and user is not invited.
    """
    db = get_database()
    rooms_collection = db["rooms"]

    oid = to_object_id(room_id)
    query = {"$or": [{"room_id": room_id}]}
    if oid is not None:
        query["$or"].append({"_id": oid})

    room = await rooms_collection.find_one(query)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    if not room.get("is_public", True):
        owner_str = str(room["owner_id"])
        members_str = [str(m) for m in room.get("members", [])]
        if user_id != owner_str and user_id not in members_str:
            raise HTTPException(status_code=403, detail="This room is private")

    # Add user to members if not already present
    await rooms_collection.update_one(
        {"_id": room["_id"]},
        {
            "$addToSet": {"members": user_id},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
    )

    updated_room = await rooms_collection.find_one({"_id": room["_id"]})
    logger.info(f"User {user_id} joined room {room['room_id']}")
    return serialize_doc(updated_room)


async def update_thumbnail(room_id: str, thumbnail_url: str) -> None:
    """Update the room's thumbnail URL after an export/snapshot."""
    db = get_database()
    oid = to_object_id(room_id)
    query = {"$or": [{"room_id": room_id}]}
    if oid is not None:
        query["$or"].append({"_id": oid})
    await db["rooms"].update_one(
        query,
        {"$set": {"thumbnail_url": thumbnail_url, "updated_at": datetime.now(timezone.utc)}},
    )
