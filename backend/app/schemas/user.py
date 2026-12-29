#!/usr/bin/env python3
"""
User schemas for authentication and user management.
"""

from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, pattern=r"\S")
    email: EmailStr


class PasswordInput(BaseModel):
    password: str = Field(max_length=72)

    @field_validator("password")
    @classmethod
    def validate_bytes(cls, value):
        if len(value.encode()) > 72:
            raise ValueError("Password exceeds 72 UTF-8 bytes")
        return value


class UserCreate(UserBase, PasswordInput):
    password: str = Field(..., min_length=8, max_length=72)


class UserLogin(PasswordInput):
    email: EmailStr


class UserResponse(UserBase):
    id: int
    role: str = "user"
    is_active: bool
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None