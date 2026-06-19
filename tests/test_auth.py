# ============================================================
# tests/test_auth.py
# Real-Time Collaboration Whiteboard — Auth Tests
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
async def registered_user(client: AsyncClient):
    """Register a user and return the response data."""
    response = await client.post("/api/v1/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "securepass123",
    })
    return response.json()


@pytest.fixture
async def auth_headers(registered_user):
    """Get authorization headers from a registered user."""
    token = registered_user["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ── Registration Tests ─────────────────────────────────────

@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    """Test successful user registration."""
    response = await client.post("/api/v1/auth/register", json={
        "username": "newuser",
        "email": "new@example.com",
        "password": "password123",
    })
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["username"] == "newuser"
    assert data["user"]["email"] == "new@example.com"
    assert "_id" in data["user"]
    assert "avatar_color" in data["user"]


@pytest.mark.asyncio
async def test_register_duplicate_username(client: AsyncClient, registered_user):
    """Test that duplicate username registration fails."""
    response = await client.post("/api/v1/auth/register", json={
        "username": "testuser",
        "email": "other@example.com",
        "password": "password123",
    })
    assert response.status_code == 400
    assert "already taken" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, registered_user):
    """Test that duplicate email registration fails."""
    response = await client.post("/api/v1/auth/register", json={
        "username": "differentuser",
        "email": "test@example.com",
        "password": "password123",
    })
    assert response.status_code == 400
    assert "already" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_register_missing_fields(client: AsyncClient):
    """Test that registration with missing fields fails validation."""
    response = await client.post("/api/v1/auth/register", json={
        "username": "missingfields",
    })
    assert response.status_code == 422


# ── Login Tests ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, registered_user):
    """Test successful login returns a token."""
    response = await client.post("/api/v1/auth/login", json={
        "username": "testuser",
        "password": "securepass123",
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["username"] == "testuser"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, registered_user):
    """Test login with wrong password fails."""
    response = await client.post("/api/v1/auth/login", json={
        "username": "testuser",
        "password": "wrongpassword",
    })
    assert response.status_code == 401
    assert "invalid" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    """Test login with non-existent user fails."""
    response = await client.post("/api/v1/auth/login", json={
        "username": "ghostuser",
        "password": "password123",
    })
    assert response.status_code == 401


# ── Guest Login Tests ──────────────────────────────────────

@pytest.mark.asyncio
async def test_guest_login(client: AsyncClient):
    """Test guest login returns a valid token."""
    response = await client.post("/api/v1/auth/guest")
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["is_guest"] is True
    assert data["user"]["username"].startswith("guest_")


# ── Token Validation (GET /me) ─────────────────────────────

@pytest.mark.asyncio
async def test_get_me_authenticated(client: AsyncClient, auth_headers):
    """Test getting current user profile with valid token."""
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "testuser"
    assert data["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_get_me_no_token(client: AsyncClient):
    """Test getting profile without token fails."""
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me_invalid_token(client: AsyncClient):
    """Test getting profile with invalid token fails."""
    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalidtoken123"},
    )
    assert response.status_code == 401


# ── Health Check ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Test the health check endpoint."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
