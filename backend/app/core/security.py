#!/usr/bin/env python3
"""
Security utilities: password hashing, JWT token creation and verification.
"""

import os
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv

from app.core.config import BASE_DIR

# In non-production environments, load .env from project root or backend/.
if os.getenv("APP_ENV") != "production":
    load_dotenv(BASE_DIR / ".env")
    load_dotenv(BASE_DIR / "backend" / ".env")

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    if os.getenv("APP_ENV", "production") in {"development", "test"}:
        SECRET_KEY = secrets.token_urlsafe(48)
    else:
        raise RuntimeError("Set SECRET_KEY to a random secret of at least 32 characters")

PLACEHOLDERS = ("replace-with", "change-this", "change-me", "your-secret", "replace-me")
if SECRET_KEY.lower().startswith(PLACEHOLDERS) or len(SECRET_KEY.strip()) < 32:
    raise RuntimeError("Set SECRET_KEY to a random secret of at least 32 characters")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())
    except ValueError:
        return False


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    """Verify and decode a JWT token. Returns payload or None if invalid."""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    except jwt.InvalidTokenError:
        return None
