#!/usr/bin/env python3
"""
Station routes: list stations, get station by code, admin station management.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.station import StationResponse, StationCreate, StationUpdate
from app.services.station_service import (
    get_all_stations,
    get_station_by_code,
    suggest_stations,
    create_station,
    update_station,
)
from app.core.dependencies import get_current_user, get_current_admin_user
from app.models.user import User

router = APIRouter(prefix="/api/stations", tags=["Stations"])


@router.get("", response_model=List[StationResponse])
def list_stations(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    """Get list of all active stations."""
    return get_all_stations(db, skip=skip, limit=limit)


@router.get("/suggest", response_model=List[StationResponse])
def suggest_stations_endpoint(
    q: str = Query(..., min_length=1, max_length=60, description="Station code or name query"),
    limit: int = Query(10, ge=1, le=25),
    db: Session = Depends(get_db),
):
    """Autocomplete station suggestions by code or name."""
    return suggest_stations(db, q, limit=limit)


@router.get("/{station_code}", response_model=StationResponse)
def get_station(station_code: str, db: Session = Depends(get_db)):
    """Get station details by station code."""
    station = get_station_by_code(db, station_code.strip().upper())
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found")
    return station


# Admin routes
@router.post("", response_model=StationResponse, status_code=status.HTTP_201_CREATED)
def admin_create_station(
    station_data: StationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Add a new station (admin only)."""
    return create_station(db, station_data)


@router.put("/{station_code}", response_model=StationResponse)
def admin_update_station(
    station_code: str,
    station_data: StationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Update station details (admin only)."""
    station = update_station(db, station_code, station_data)
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found")
    return station