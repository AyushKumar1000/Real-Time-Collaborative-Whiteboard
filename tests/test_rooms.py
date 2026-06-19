# ============================================================
# tests/test_rooms.py
# Real-Time Collaboration Whiteboard — Room Tests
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
        "username": "roomtestuser",
        "email": "rooms@example.com",
        "password": "securepass123",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def second_auth_headers(client: AsyncClient):
    """Register a second user and return auth headers."""
    resp = await client.post("/api/v1/auth/register", json={
        "username": "roomtestuser2",
        "email": "rooms2@example.com",
        "password": "securepass123",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def created_room(client: AsyncClient, auth_headers):
    """Create a room and return its data."""
    resp = await client.post("/api/v1/rooms", json={
        "name": "Test Whiteboard",
        "is_public": True,
    }, headers=auth_headers)
    return resp.json()


# ── Create Room Tests ──────────────────────────────────────

@pytest.mark.asyncio
async def test_create_room(client: AsyncClient, auth_headers):
    """Test creating a new room."""
    response = await client.post("/api/v1/rooms", json={
        "name": "My Room",
        "is_public": True,
    }, headers=auth_headers)
    assert response.status_code in (200, 201)
    data = response.json()
    assert data["name"] == "My Room"
    assert data["is_public"] is True
    assert "room_code" in data
    assert len(data["room_code"]) > 0


@pytest.mark.asyncio
async def test_create_room_private(client: AsyncClient, auth_headers):
    """Test creating a private room."""
    response = await client.post("/api/v1/rooms", json={
        "name": "Secret Room",
        "is_public": False,
    }, headers=auth_headers)
    assert response.status_code in (200, 201)
    data = response.json()
    assert data["is_public"] is False


@pytest.mark.asyncio
async def test_create_room_unauthorized(client: AsyncClient):
    """Test that creating a room without auth fails."""
    response = await client.post("/api/v1/rooms", json={
        "name": "Unauthorized Room",
    })
    assert response.status_code == 401


# ── List Rooms Tests ───────────────────────────────────────

@pytest.mark.asyncio
async def test_list_rooms(client: AsyncClient, auth_headers, created_room):
    """Test listing rooms returns the created room."""
    response = await client.get("/api/v1/rooms", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    room_names = [r["name"] for r in data]
    assert "Test Whiteboard" in room_names


# ── Get Room Tests ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_room(client: AsyncClient, auth_headers, created_room):
    """Test getting a specific room by ID."""
    room_id = created_room.get("id") or created_room.get("_id")
    response = await client.get(f"/api/v1/rooms/{room_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Whiteboard"


@pytest.mark.asyncio
async def test_get_room_not_found(client: AsyncClient, auth_headers):
    """Test getting a non-existent room returns 404."""
    response = await client.get("/api/v1/rooms/000000000000000000000000", headers=auth_headers)
    assert response.status_code == 404


# ── Update Room Tests ──────────────────────────────────────

@pytest.mark.asyncio
async def test_update_room(client: AsyncClient, auth_headers, created_room):
    """Test updating a room's name."""
    room_id = created_room.get("id") or created_room.get("_id")
    response = await client.put(f"/api/v1/rooms/{room_id}", json={
        "name": "Updated Whiteboard",
    }, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Whiteboard"


# ── Delete Room Tests ──────────────────────────────────────

@pytest.mark.asyncio
async def test_delete_room(client: AsyncClient, auth_headers):
    """Test deleting a room."""
    # Create a room to delete
    create_resp = await client.post("/api/v1/rooms", json={
        "name": "Room to Delete",
    }, headers=auth_headers)
    room_id = create_resp.json().get("id") or create_resp.json().get("_id")

    response = await client.delete(f"/api/v1/rooms/{room_id}", headers=auth_headers)
    assert response.status_code in (200, 204)

    # Verify it's gone
    get_resp = await client.get(f"/api/v1/rooms/{room_id}", headers=auth_headers)
    assert get_resp.status_code == 404


# ── Join Room Tests ────────────────────────────────────────

@pytest.mark.asyncio
async def test_join_room(client: AsyncClient, auth_headers, second_auth_headers, created_room):
    """Test a second user joining a room."""
    room_id = created_room.get("id") or created_room.get("_id")
    response = await client.post(
        f"/api/v1/rooms/{room_id}/join",
        headers=second_auth_headers,
    )
    assert response.status_code == 200
