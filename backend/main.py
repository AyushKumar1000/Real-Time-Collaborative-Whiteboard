# ============================================================
# backend/main.py
# Real-Time Collaboration Whiteboard — FastAPI Application Entry Point
# ============================================================

import json
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import close_mongodb_connection, connect_to_mongodb
from backend.services.auth_service import decode_access_token
from backend.utils.logger import get_logger
from backend.websocket.connection_manager import manager
from backend.websocket.event_handler import handle_ws_event

# ── Routers ──────────────────────────────────────────────────
from backend.routers.auth import router as auth_router
from backend.routers.rooms import router as rooms_router
from backend.routers.canvas import router as canvas_router
from backend.routers.export import router as export_router

logger = get_logger(__name__)


# ── Application Lifespan ─────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage startup and shutdown lifecycle events."""
    # Startup
    logger.info("Starting Real-Time Collaboration Whiteboard...")
    await connect_to_mongodb()
    logger.info("MongoDB connected and indexes created.")
    yield
    # Shutdown
    logger.info("Shutting down...")
    await close_mongodb_connection()
    logger.info("MongoDB connection closed.")


# ── FastAPI App ──────────────────────────────────────────────

app = FastAPI(
    title="Real-Time Collaboration Whiteboard",
    description="A real-time collaborative whiteboard with WebSocket sync, CRDT conflict resolution, and event sourcing.",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS Middleware ──────────────────────────────────────────

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Mount Static Files (Frontend) ────────────────────────────

app.mount("/static", StaticFiles(directory="frontend"), name="static")

# ── Include Routers ──────────────────────────────────────────

app.include_router(auth_router, prefix="/api/v1")
app.include_router(rooms_router, prefix="/api/v1")
app.include_router(canvas_router, prefix="/api/v1")
app.include_router(export_router, prefix="/api/v1")


# ── Root Endpoint ────────────────────────────────────────────

@app.get("/")
async def root():
    """Redirect to the frontend app."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/static/index.html")


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "whiteboard"}


# ── WebSocket Endpoint ───────────────────────────────────────

@app.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: str,
    token: str = Query(default=""),
):
    """
    WebSocket endpoint for real-time collaboration.

    URL: ws://host/ws/{room_id}?token={jwt}

    1. Validate JWT token from query parameter.
    2. Connect the user to the room.
    3. Listen for incoming events and route them.
    4. Handle disconnection gracefully.
    """
    # ── Authenticate the WebSocket connection ────────────────
    user_id = ""
    username = "Guest"
    avatar_color = "#888888"

    if token:
        payload = decode_access_token(token)
        if payload:
            user_id = payload.get("sub", "")
            username = payload.get("username", "Guest")

            # Fetch full user info if not a guest
            if not payload.get("is_guest", False):
                from backend.database import get_database
                from bson import ObjectId
                try:
                    db = get_database()
                    user_doc = await db["users"].find_one({"_id": ObjectId(user_id)})
                    if user_doc:
                        username = user_doc.get("username", username)
                        avatar_color = user_doc.get("avatar_color", avatar_color)
                except Exception:
                    pass
            else:
                import random
                avatar_color = "#{:06x}".format(random.randint(0, 0xFFFFFF))
        else:
            # Invalid token — allow as guest with limited functionality
            import uuid
            user_id = f"guest_{uuid.uuid4().hex[:8]}"
            username = user_id
    else:
        # No token — guest mode
        import uuid
        user_id = f"guest_{uuid.uuid4().hex[:8]}"
        username = user_id

    # ── Connect to room ──────────────────────────────────────
    conn_info = None
    try:
        conn_info = await manager.connect(
            websocket=websocket,
            room_id=room_id,
            user_id=user_id,
            username=username,
            avatar_color=avatar_color,
        )

        # ── Main message loop ────────────────────────────────
        while True:
            raw_message = await websocket.receive_text()
            try:
                data = json.loads(raw_message)
                await handle_ws_event(
                    data=data,
                    user_id=user_id,
                    username=username,
                    avatar_color=avatar_color,
                    room_id=room_id,
                )
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON from {username}: {raw_message[:100]}")
            except Exception as e:
                logger.error(f"Error processing WS message: {e}", exc_info=True)

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {username} from room {room_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
    finally:
        if conn_info:
            try:
                await manager.disconnect(conn_info, room_id)
            except Exception as e:
                logger.error(f"Error during disconnect cleanup: {e}")
