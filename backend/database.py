# ============================================================
# backend/database.py
# Real-Time Collaboration Whiteboard — Motor Async MongoDB Layer
# ============================================================

from datetime import datetime
from typing import Any, Dict, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from backend.config import get_settings

# ── Module-level state ───────────────────────────────────────
_client: Optional[AsyncIOMotorClient] = None
_database: Optional[AsyncIOMotorDatabase] = None


async def connect_to_mongodb() -> None:
    """Open the Motor client and store the database handle."""
    global _client, _database
    settings = get_settings()
    _client = AsyncIOMotorClient(settings.MONGODB_URI)
    _database = _client[settings.MONGODB_DB_NAME]
    await create_indexes()


async def close_mongodb_connection() -> None:
    """Gracefully shut down the Motor client."""
    global _client, _database
    if _client is not None:
        _client.close()
        _client = None
        _database = None


def get_database() -> AsyncIOMotorDatabase:
    """Return the active database handle (call after connect)."""
    if _database is None:
        raise RuntimeError("MongoDB is not connected. Call connect_to_mongodb() first.")
    return _database


# ── Index creation ───────────────────────────────────────────

async def create_indexes() -> None:
    """Create all required collection indexes on startup."""
    db = get_database()

    # users collection
    users = db["users"]
    await users.create_index("username", unique=True)
    await users.create_index("email", unique=True)

    # rooms collection
    rooms = db["rooms"]
    await rooms.create_index("room_id", unique=True)

    # canvas_elements collection
    canvas_elements = db["canvas_elements"]
    await canvas_elements.create_index([("room_id", 1), ("is_deleted", 1)])
    await canvas_elements.create_index("element_id")

    # draw_events collection
    draw_events = db["draw_events"]
    await draw_events.create_index([("room_id", 1), ("sequence_number", 1)])
    await draw_events.create_index("event_id")

    # sessions collection
    sessions = db["sessions"]
    await sessions.create_index([("user_id", 1), ("room_id", 1)])


# ── Serialization helpers ────────────────────────────────────

def serialize_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Convert MongoDB document for JSON serialization (ObjectId → str, datetime → ISO format)."""
    if doc is None:
        return doc
    serialized = {}
    for key, value in doc.items():
        if isinstance(value, ObjectId):
            serialized[key] = str(value)
        elif isinstance(value, datetime):
            serialized[key] = value.isoformat()
        elif isinstance(value, list):
            serialized[key] = [
                str(item) if isinstance(item, ObjectId)
                else item.isoformat() if isinstance(item, datetime)
                else item
                for item in value
            ]
        elif isinstance(value, dict):
            serialized[key] = serialize_doc(value)
        else:
            serialized[key] = value
    return serialized


def to_object_id(id_str: str) -> Optional[ObjectId]:
    """Safely convert a string to an ObjectId, returning None on failure."""
    try:
        return ObjectId(id_str)
    except Exception:
        return None
