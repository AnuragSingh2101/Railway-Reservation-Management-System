#!/usr/bin/env python3
"""
Authentication routes: register, login, profile, password change, saved passengers.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.security import get_password_hash, verify_password
from app.database import get_db
from app.models.saved_passenger import SavedPassenger
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, Token
from app.services.auth_service import register_user, authenticate_user, create_login_token

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class ProfileUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, pattern=r"\S")


class PasswordChange(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)


class SavedPassengerIn(BaseModel):
    passenger_name: str = Field(..., min_length=1, max_length=100, pattern=r"\S")
    age: int = Field(..., ge=1, le=120)
    gender: str = Field(..., pattern=r"^(Male|Female|Other)$")


class SavedPassengerOut(BaseModel):
    id: int
    passenger_name: str
    age: int
    gender: str

    model_config = {"from_attributes": True}


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user."""
    return register_user(db, user_data)


@router.post("/login", response_model=Token)
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """Authenticate user and return JWT token."""
    user = authenticate_user(db, user_data.email, user_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return create_login_token(user)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update the authenticated user's display name."""
    current_user.name = payload.name.strip()
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password")
def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the authenticated user's password."""
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    current_user.password_hash = get_password_hash(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/saved-passengers", response_model=List[SavedPassengerOut])
def list_saved_passengers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List saved frequent passengers for the current user."""
    return (
        db.query(SavedPassenger)
        .filter(SavedPassenger.user_id == current_user.id)
        .order_by(SavedPassenger.id.asc())
        .all()
    )


@router.post("/saved-passengers", response_model=SavedPassengerOut, status_code=status.HTTP_201_CREATED)
def add_saved_passenger(
    payload: SavedPassengerIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save a frequent passenger for quick booking."""
    pax = SavedPassenger(
        user_id=current_user.id,
        passenger_name=payload.passenger_name.strip(),
        age=payload.age,
        gender=payload.gender,
    )
    db.add(pax)
    db.commit()
    db.refresh(pax)
    return pax


@router.delete("/saved-passengers/{passenger_id}")
def delete_saved_passenger(
    passenger_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a saved passenger owned by the current user."""
    pax = db.query(SavedPassenger).filter_by(id=passenger_id, user_id=current_user.id).first()
    if not pax:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved passenger not found")
    db.delete(pax)
    db.commit()
    return {"message": "Saved passenger deleted"}