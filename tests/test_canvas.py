# ============================================================
# tests/test_canvas.py
# Real-Time Collaboration Whiteboard — Canvas API Tests
# ============================================================

import pytest
from httpx import ASGITransport, AsyncClient

from backend.main import app


@pytest.fixture
async def client():
    """Create an async HTTP test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_headers(client: AsyncClient):
    """Register a user and return auth headers."""
    resp = await client.post("/api/v1/auth/register", json={
        "username": "canvasuser",
        "email": "canvas@example.com",
        "password": "securepass123",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def room_id(client: AsyncClient, auth_headers):
    """Create a room and return its ID."""
    resp = await client.post("/api/v1/rooms", json={
        "name": "Canvas Test Room",
        "is_public": True,
    }, headers=auth_headers)
    data = resp.json()
    return data.get("id") or data.get("_id")


# ── Get Canvas State Tests ─────────────────────────────────

@pytest.mark.asyncio
async def test_get_canvas_empty(client: AsyncClient, auth_headers, room_id):
    """Test getting canvas state for a new (empty) room."""
    response = await client.get(
        f"/api/v1/canvas/{room_id}",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, (list, dict))


@pytest.mark.asyncio
async def test_get_canvas_unauthorized(client: AsyncClient, room_id):
    """Test getting canvas state without auth fails."""
    response = await client.get(f"/api/v1/canvas/{room_id}")
    assert response.status_code == 401


# ── Submit Snapshot Tests ──────────────────────────────────

@pytest.mark.asyncio
async def test_submit_snapshot(client: AsyncClient, auth_headers, room_id):
    """Test submitting a canvas snapshot."""
    snapshot_elements = [
        {
            "element_id": "test_el_001",
            "type": "freehand",
            "data": {
                "points": [{"x": 10, "y": 10}, {"x": 50, "y": 50}],
                "strokeColor": "#ffffff",
                "strokeWidth": 2,
            },
        },
        {
            "element_id": "test_el_002",
            "type": "rect",
            "data": {
                "x": 100,
                "y": 100,
                "width": 200,
                "height": 150,
                "strokeColor": "#ff0000",
                "strokeWidth": 3,
                "fill": "transparent",
            },
        },
    ]

    response = await client.post(
        f"/api/v1/canvas/{room_id}/snapshot",
        json={"elements": snapshot_elements},
        headers=auth_headers,
    )
    assert response.status_code in (200, 201)


@pytest.mark.asyncio
async def test_snapshot_then_get(client: AsyncClient, auth_headers, room_id):
    """Test that a snapshot can be retrieved after submission."""
    elements = [
        {
            "element_id": "persist_el_001",
            "type": "circle",
            "data": {
                "cx": 200,
                "cy": 200,
                "radius": 50,
                "strokeColor": "#00ff00",
                "strokeWidth": 2,
            },
        },
    ]

    # Submit snapshot
    await client.post(
        f"/api/v1/canvas/{room_id}/snapshot",
        json={"elements": elements},
        headers=auth_headers,
    )

    # Retrieve canvas state
    response = await client.get(
        f"/api/v1/canvas/{room_id}",
        headers=auth_headers,
    )
    assert response.status_code == 200


# ── Export Tests ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_export_json(client: AsyncClient, auth_headers, room_id):
    """Test JSON export of canvas."""
    response = await client.get(
        f"/api/v1/export/{room_id}?format=json",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, (list, dict))


@pytest.mark.asyncio
async def test_export_png(client: AsyncClient, auth_headers, room_id):
    """Test PNG export of canvas."""
    response = await client.get(
        f"/api/v1/export/{room_id}?format=png",
        headers=auth_headers,
    )
    assert response.status_code == 200
    content_type = response.headers.get("content-type", "")
    assert "image" in content_type or "png" in content_type
