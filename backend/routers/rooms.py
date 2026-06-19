# ============================================================
# backend/routers/rooms.py
# Real-Time Collaboration Whiteboard — Room CRUD Endpoints
# ============================================================

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status

from backend.models.room import RoomCreate, RoomUpdate
from backend.services.auth_service import get_current_user, get_optional_user
from backend.services.room_service import (
    create_room,
    delete_room,
    get_room_by_id,
    join_room,
    list_public_rooms,
    list_rooms_for_user,
    update_room,
)
from backend.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/rooms", tags=["Rooms"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_new_room(
    room_data: RoomCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Create a new whiteboard room.

    The authenticated user becomes the owner and first member.
    """
    room = await create_room(room_data, current_user["_id"])
    return room


@router.get("")
async def list_rooms(
    current_user: Dict[str, Any] = Depends(get_optional_user),
) -> List[Dict[str, Any]]:
    """
    List rooms for the authenticated user, or public rooms for guests.
    """
    if current_user:
        user_rooms = await list_rooms_for_user(current_user["_id"])
        if not user_rooms:
            return await list_public_rooms()
        return user_rooms
    else:
        return await list_public_rooms()


@router.get("/public")
async def get_public_rooms() -> List[Dict[str, Any]]:
    """List all public rooms."""
    return await list_public_rooms()


@router.get("/{room_id}")
async def get_room(
    room_id: str,
    current_user: Dict[str, Any] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """
    Get a room by its shareable room code.

    Public rooms are accessible by anyone; private rooms require membership.
    """
    room = await get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    # Private room access check
    if not room.get("is_public", True):
        if current_user is None:
            raise HTTPException(status_code=403, detail="Authentication required for private rooms")
        user_id = current_user["_id"]
        members_str = [str(m) for m in room.get("members", [])]
        if user_id not in members_str and str(room.get("owner_id")) != user_id:
            raise HTTPException(status_code=403, detail="You don't have access to this room")

    return room


@router.put("/{room_id}")
async def update_room_details(
    room_id: str,
    update_data: RoomUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Update room details (name, public/private toggle).
    Only the room owner can update.
    """
    return await update_room(room_id, update_data, current_user["_id"])


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_room_endpoint(
    room_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> None:
    """
    Delete a room and all associated data.
    Only the room owner can delete.
    """
    await delete_room(room_id, current_user["_id"])


@router.post("/{room_id}/join")
async def join_room_endpoint(
    room_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Join a room by its shareable room code.

    Adds the authenticated user to the room's member list.
    """
    return await join_room(room_id, current_user["_id"])
