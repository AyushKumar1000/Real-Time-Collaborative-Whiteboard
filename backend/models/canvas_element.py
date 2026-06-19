# ============================================================
# backend/models/canvas_element.py
# Real-Time Collaboration Whiteboard — Canvas Element Models
# ============================================================

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator


class ElementType(str, Enum):
    """Supported canvas element types."""
    FREEHAND = "freehand"
    RECT = "rect"
    CIRCLE = "circle"
    LINE = "line"
    TEXT = "text"


class CanvasElementCreate(BaseModel):
    """Schema received from client when creating/updating an element."""
    element_id: str = Field(..., min_length=1)
    type: ElementType
    data: Dict[str, Any] = Field(default_factory=dict)
    vector_clock: Dict[str, int] = Field(default_factory=dict)

    @field_validator("data")
    @classmethod
    def validate_data(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(v, dict):
            raise ValueError("Element data must be a dictionary")
        return v


class CanvasElement(BaseModel):
    """Full canvas element as stored in MongoDB."""
    room_id: str
    element_id: str
    type: ElementType
    data: Dict[str, Any] = Field(default_factory=dict)
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_deleted: bool = False
    vector_clock: Dict[str, int] = Field(default_factory=dict)


class CanvasElementResponse(BaseModel):
    """Schema returned to the client."""
    id: str = Field("", alias="_id")
    room_id: str
    element_id: str
    type: str
    data: Dict[str, Any] = {}
    created_by: str
    created_at: datetime
    updated_at: datetime
    is_deleted: bool = False
    vector_clock: Dict[str, int] = {}

    class Config:
        populate_by_name = True
