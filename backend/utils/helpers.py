# ============================================================
# backend/utils/helpers.py
# Real-Time Collaboration Whiteboard — Miscellaneous Utilities
# ============================================================

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId


def generate_uuid() -> str:
    """Generate a new UUID4 string for element/event IDs."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return current UTC datetime (timezone-aware)."""
    return datetime.now(timezone.utc)


def serialize_datetime(dt: datetime) -> str:
    """Convert a datetime to ISO 8601 string."""
    return dt.isoformat()


def safe_object_id(value: Any) -> Optional[ObjectId]:
    """Convert a value to ObjectId if valid, otherwise return None."""
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    return None


def timestamp_iso() -> str:
    """Return current UTC time as ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()
