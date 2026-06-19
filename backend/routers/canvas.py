# ============================================================
# backend/routers/canvas.py
# Real-Time Collaboration Whiteboard — Canvas State Endpoints
# ============================================================

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException

from backend.services.auth_service import get_current_user, get_optional_user
from backend.services.canvas_service import get_canvas_elements, save_snapshot
from backend.services.room_service import get_room_by_id
from backend.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/canvas", tags=["Canvas"])


@router.get("/{room_id}")
async def get_canvas_state(
    room_id: str,
    current_user: Dict[str, Any] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """
    Get the current canvas state for a room.

    Returns all active (non-deleted) canvas elements.
    """
    room = await get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    # Private room access check
    if not room.get("is_public", True) and current_user is None:
        raise HTTPException(status_code=403, detail="Authentication required")

    elements = await get_canvas_elements(room_id)

    return {
        "room_id": room_id,
        "element_count": len(elements),
        "elements": elements,
    }


@router.post("/{room_id}/snapshot")
async def submit_snapshot(
    room_id: str,
    snapshot_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Submit a canvas snapshot (periodic auto-save from clients).

    Bulk upserts all elements in the snapshot to the database.
    """
    room = await get_room_by_id(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    elements = snapshot_data.get("elements", [])
    count = await save_snapshot(room_id, elements)

    return {
        "room_id": room_id,
        "saved_count": count,
        "message": "Snapshot saved successfully",
    }
