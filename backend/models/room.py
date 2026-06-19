# ============================================================
# backend/models/room.py
# Real-Time Collaboration Whiteboard — Room Pydantic Models
# ============================================================

import random
import string
from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


def _generate_room_code() -> str:
    """Generate a short shareable room code like 'abc-123'."""
    part1 = "".join(random.choices(string.ascii_lowercase, k=3))
    part2 = "".join(random.choices(string.digits, k=3))
    return f"{part1}-{part2}"


class RoomCreate(BaseModel):
    """Schema for creating a new room."""
    name: str = Field(..., min_length=1, max_length=100)
    is_public: bool = Field(default=True)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 1:
            raise ValueError("Room name cannot be empty")
        return cleaned


class RoomInDB(BaseModel):
    """Internal representation stored in MongoDB."""
    room_id: str = Field(default_factory=_generate_room_code)
    name: str
    owner_id: str
    members: List[str] = Field(default_factory=list)
    is_public: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    thumbnail_url: str = ""


class RoomResponse(BaseModel):
    """Schema returned to the client."""
    id: str = Field(..., alias="_id")
    room_id: str
    name: str
    owner_id: str
    members: List[str] = []
    is_public: bool = True
    created_at: datetime
    updated_at: datetime
    thumbnail_url: str = ""

    class Config:
        populate_by_name = True


class RoomUpdate(BaseModel):
    """Schema for updating a room."""
    name: Optional[str] = None
    is_public: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip()
            if len(cleaned) < 1:
                raise ValueError("Room name cannot be empty")
            return cleaned
        return v
