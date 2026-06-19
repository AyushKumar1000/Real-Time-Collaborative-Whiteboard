# ============================================================
# backend/models/user.py
# Real-Time Collaboration Whiteboard — User Pydantic Models
# ============================================================

import random
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


def _random_avatar_color() -> str:
    """Generate a random hex color for user avatar / cursor."""
    return "#{:06x}".format(random.randint(0, 0xFFFFFF))


class UserCreate(BaseModel):
    """Schema for user registration request."""
    username: str = Field(..., min_length=3, max_length=30)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        if not v.isalnum() and "_" not in v and "-" not in v:
            raise ValueError("Username must be alphanumeric (underscores and hyphens allowed)")
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Username must be at least 3 characters")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Invalid email format")
        return v


class UserLogin(BaseModel):
    """Schema for login request."""
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class UserInDB(BaseModel):
    """Internal representation stored in MongoDB."""
    username: str
    email: str
    hashed_password: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    avatar_color: str = Field(default_factory=_random_avatar_color)


class UserResponse(BaseModel):
    """Schema returned to the client (no password)."""
    id: str = Field(..., alias="_id")
    username: str
    email: str
    avatar_color: str
    created_at: datetime
    last_seen: datetime

    class Config:
        populate_by_name = True


class TokenResponse(BaseModel):
    """Schema for JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user: Optional[UserResponse] = None
