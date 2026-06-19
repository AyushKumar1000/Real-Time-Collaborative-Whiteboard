# ============================================================
# backend/models/event.py
# Real-Time Collaboration Whiteboard — Draw Event Models
# ============================================================

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict

from pydantic import BaseModel, Field, field_validator


class OperationType(str, Enum):
    """Supported draw event operations."""
    ADD = "add"
    UPDATE = "update"
    DELETE = "delete"
    CLEAR = "clear"


class DrawEventCreate(BaseModel):
    """Schema received from client for a new draw event."""
    event_id: str = Field(..., min_length=1)
    operation: OperationType
    element_id: str = ""
    payload: Dict[str, Any] = Field(default_factory=dict)
    vector_clock: Dict[str, int] = Field(default_factory=dict)

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(v, dict):
            raise ValueError("Payload must be a dictionary")
        return v


class DrawEvent(BaseModel):
    """Full draw event as stored in MongoDB."""
    room_id: str
    event_id: str
    operation: OperationType
    element_id: str = ""
    payload: Dict[str, Any] = Field(default_factory=dict)
    user_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sequence_number: int = 0
    vector_clock: Dict[str, int] = Field(default_factory=dict)


class DrawEventResponse(BaseModel):
    """Schema returned to the client."""
    id: str = Field("", alias="_id")
    room_id: str
    event_id: str
    operation: str
    element_id: str = ""
    payload: Dict[str, Any] = {}
    user_id: str
    timestamp: datetime
    sequence_number: int = 0
    vector_clock: Dict[str, int] = {}

    class Config:
        populate_by_name = True
