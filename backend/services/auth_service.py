# ============================================================
# backend/services/auth_service.py
# Real-Time Collaboration Whiteboard — Authentication Service
# ============================================================

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from backend.config import get_settings
from backend.database import get_database, serialize_doc
from backend.models.user import UserCreate, UserInDB
from backend.utils.logger import get_logger

logger = get_logger(__name__)

# ── Password hashing ────────────────────────────────────────
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# ── Bearer token scheme ─────────────────────────────────────
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token.

    Args:
        data: Claims to encode (must include 'sub' for user ID).
        expires_delta: Optional custom expiration. Falls back to settings default.

    Returns:
        Encoded JWT string.
    """
    settings = get_settings()
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode and verify a JWT access token.

    Returns:
        Decoded payload dict, or None if invalid/expired.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError as e:
        logger.warning(f"JWT decode error: {e}")
        return None


async def register_user(user_data: UserCreate) -> Dict[str, Any]:
    """
    Register a new user in the database.

    Args:
        user_data: Validated user creation data.

    Returns:
        The created user document (serialized).

    Raises:
        HTTPException 400 if username or email already exists.
    """
    db = get_database()
    users_collection = db["users"]

    # Check for existing username or email
    existing = await users_collection.find_one(
        {"$or": [{"username": user_data.username}, {"email": user_data.email}]}
    )
    if existing:
        if existing.get("username") == user_data.username:
            raise HTTPException(status_code=400, detail="Username already taken")
        raise HTTPException(status_code=400, detail="Email already registered")

    user_in_db = UserInDB(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
    )

    result = await users_collection.insert_one(user_in_db.model_dump())
    created_user = await users_collection.find_one({"_id": result.inserted_id})
    logger.info(f"User registered: {user_data.username}")
    return serialize_doc(created_user)


async def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """
    Authenticate a user by username and password.

    Returns:
        Serialized user document if credentials are valid, else None.
    """
    db = get_database()
    users_collection = db["users"]
    user = await users_collection.find_one({"username": username})

    if user is None:
        return None
    if not verify_password(password, user["hashed_password"]):
        return None

    # Update last_seen
    await users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": {"last_seen": datetime.now(timezone.utc)}},
    )

    return serialize_doc(user)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict[str, Any]:
    """
    FastAPI dependency: extract and verify the current user from the JWT bearer token.

    Raises:
        HTTPException 401 if token is missing, invalid, or user not found.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    # Handle guest users (their IDs are not valid ObjectIds)
    if payload.get("is_guest", False) or (isinstance(user_id, str) and user_id.startswith("guest_")):
        return {
            "_id": user_id,
            "username": payload.get("username", user_id),
            "email": "",
            "avatar_color": "#888888",
            "is_guest": True,
            "created_at": None,
            "last_seen": None,
        }

    try:
        db = get_database()
        user = await db["users"].find_one({"_id": ObjectId(user_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID",
        )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return serialize_doc(user)


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[Dict[str, Any]]:
    """
    FastAPI dependency: optionally extract current user (for guest mode).
    Returns None if no valid token is provided, instead of raising an error.
    """
    if credentials is None:
        return None

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        return None

    user_id = payload.get("sub")
    if user_id is None:
        return None

    # Handle guest users (their IDs are not valid ObjectIds)
    if payload.get("is_guest", False) or (isinstance(user_id, str) and user_id.startswith("guest_")):
        return {
            "_id": user_id,
            "username": payload.get("username", user_id),
            "email": "",
            "avatar_color": "#888888",
            "is_guest": True,
            "created_at": None,
            "last_seen": None,
        }

    try:
        db = get_database()
        user = await db["users"].find_one({"_id": ObjectId(user_id)})
    except Exception:
        return None

    if user is None:
        return None

    return serialize_doc(user)
