# ============================================================
# backend/routers/auth.py
# Real-Time Collaboration Whiteboard — Auth Endpoints
# ============================================================

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import serialize_doc
from backend.models.user import TokenResponse, UserCreate, UserLogin, UserResponse
from backend.services.auth_service import (
    authenticate_user,
    create_access_token,
    get_current_user,
    register_user,
)
from backend.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate) -> Dict[str, Any]:
    """
    Register a new user account.

    Returns a JWT access token along with the user profile.
    """
    user = await register_user(user_data)

    access_token = create_access_token(data={"sub": user["_id"], "username": user["username"]})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "_id": user["_id"],
            "username": user["username"],
            "email": user["email"],
            "avatar_color": user["avatar_color"],
            "created_at": user["created_at"],
            "last_seen": user["last_seen"],
        },
    }


@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin) -> Dict[str, Any]:
    """
    Authenticate and receive a JWT access token.
    """
    user = await authenticate_user(credentials.username, credentials.password)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user["_id"], "username": user["username"]})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "_id": user["_id"],
            "username": user["username"],
            "email": user["email"],
            "avatar_color": user["avatar_color"],
            "created_at": user["created_at"],
            "last_seen": user["last_seen"],
        },
    }


@router.get("/me")
async def get_me(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Get the current authenticated user's profile.
    """
    return {
        "_id": current_user["_id"],
        "username": current_user["username"],
        "email": current_user["email"],
        "avatar_color": current_user["avatar_color"],
        "created_at": current_user["created_at"],
        "last_seen": current_user["last_seen"],
    }


@router.post("/guest")
async def guest_login() -> Dict[str, Any]:
    """
    Create a temporary guest session.

    Returns a JWT with limited permissions and a generated guest identity.
    """
    import random
    import string

    guest_id = "guest_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    avatar_color = "#{:06x}".format(random.randint(0, 0xFFFFFF))

    access_token = create_access_token(
        data={
            "sub": guest_id,
            "username": guest_id,
            "is_guest": True,
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "_id": guest_id,
            "username": guest_id,
            "email": "",
            "avatar_color": avatar_color,
            "created_at": None,
            "last_seen": None,
            "is_guest": True,
        },
    }
