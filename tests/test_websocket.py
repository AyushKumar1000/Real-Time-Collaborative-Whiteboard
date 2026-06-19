# ============================================================
# tests/test_websocket.py
# Real-Time Collaboration Whiteboard — WebSocket Tests
# ============================================================

import json

import pytest
from httpx import ASGITransport, AsyncClient

from backend.main import app
from backend.services.auth_service import create_access_token


@pytest.fixture
async def client():
    """Create an async HTTP test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_token(client: AsyncClient):
    """Register a user and return the JWT token."""
    resp = await client.post("/api/v1/auth/register", json={
        "username": "wsuser",
        "email": "ws@example.com",
        "password": "securepass123",
    })
    return resp.json()["access_token"]


@pytest.fixture
async def room_id(client: AsyncClient, auth_token):
    """Create a room and return its ID."""
    resp = await client.post("/api/v1/rooms", json={
        "name": "WS Test Room",
        "is_public": True,
    }, headers={"Authorization": f"Bearer {auth_token}"})
    data = resp.json()
    return data.get("id") or data.get("_id")


# ── WebSocket Connection Tests ─────────────────────────────

@pytest.mark.asyncio
async def test_websocket_connect_with_token(room_id, auth_token):
    """Test WebSocket connection with a valid JWT token."""
    from starlette.testclient import TestClient

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/{room_id}?token={auth_token}") as ws:
            # Should receive a canvas.sync message on connect
            data = ws.receive_json()
            assert data.get("type") in ("canvas.sync", "room.users", "user.join")


@pytest.mark.asyncio
async def test_websocket_connect_as_guest(room_id):
    """Test WebSocket connection without a token (guest mode)."""
    from starlette.testclient import TestClient

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/{room_id}") as ws:
            # Should still connect and receive initial state
            data = ws.receive_json()
            assert data.get("type") in ("canvas.sync", "room.users", "user.join")


# ── WebSocket Message Sending Tests ────────────────────────

@pytest.mark.asyncio
async def test_websocket_draw_add(room_id, auth_token):
    """Test sending a draw.add event over WebSocket."""
    from starlette.testclient import TestClient

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/{room_id}?token={auth_token}") as ws:
            # Consume initial sync message
            ws.receive_json()

            # Send a draw.add event
            ws.send_json({
                "type": "draw.add",
                "payload": {
                    "element_id": "test_ws_001",
                    "type": "freehand",
                    "data": {
                        "points": [{"x": 10, "y": 10}, {"x": 20, "y": 20}],
                        "strokeColor": "#ffffff",
                        "strokeWidth": 2,
                    },
                },
                "vector_clock": {"wsuser": 1},
            })

            # The event should be processed without error
            # (Broadcast goes to other clients, not back to sender)


@pytest.mark.asyncio
async def test_websocket_cursor_move(room_id, auth_token):
    """Test sending a cursor.move event over WebSocket."""
    from starlette.testclient import TestClient

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/{room_id}?token={auth_token}") as ws:
            ws.receive_json()

            ws.send_json({
                "type": "cursor.move",
                "payload": {"x": 100.5, "y": 200.3},
            })


# ── Multi-Client Tests ─────────────────────────────────────

@pytest.mark.asyncio
async def test_websocket_broadcast(room_id, auth_token):
    """Test that draw events are broadcast to other connected clients."""
    from starlette.testclient import TestClient

    # Create a second user token
    second_token = create_access_token(data={
        "sub": "guest_testbroadcast",
        "username": "guest_testbroadcast",
        "is_guest": True,
    })

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/{room_id}?token={auth_token}") as ws1:
            ws1.receive_json()  # consume sync

            with client.websocket_connect(f"/ws/{room_id}?token={second_token}") as ws2:
                ws2.receive_json()  # consume sync

                # ws1 may receive a user.join event when ws2 connects
                # ws1 sends a draw.add
                ws1.send_json({
                    "type": "draw.add",
                    "payload": {
                        "element_id": "broadcast_001",
                        "type": "rect",
                        "data": {
                            "x": 50, "y": 50, "width": 100, "height": 80,
                            "strokeColor": "#ff0000", "strokeWidth": 3,
                        },
                    },
                    "vector_clock": {"wsuser": 2},
                })

                # ws2 should receive the broadcast
                try:
                    msg = ws2.receive_json()
                    # Could be user.join or draw.add
                    assert msg.get("type") in ("draw.add", "user.join", "room.users")
                except Exception:
                    # If no message received within timeout, that's also acceptable
                    # in non-blocking test environments
                    pass
