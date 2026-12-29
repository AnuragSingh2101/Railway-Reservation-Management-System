#!/usr/bin/env python3
"""
Station service - station management.
"""

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.station import Station
from app.schemas.station import StationCreate, StationUpdate
from fastapi import HTTPException, status


def get_all_stations(db: Session, skip: int = 0, limit: int = 100, *,
                    include_inactive: bool = False):
    query = db.query(Station)
    if not include_inactive:
        query = query.filter(Station.is_active.is_(True))
    return query.order_by(Station.id).offset(skip).limit(limit).all()


def get_station_by_code(db: Session, station_code: str) -> Station | None:
    """Get a station by station code."""
    return db.query(Station).filter(Station.station_code == station_code, Station.is_active.is_(True)).first()


def get_station_by_id(db: Session, station_id: int) -> Station | None:
    """Get a station by ID."""
    return db.query(Station).filter(Station.id == station_id).first()


def suggest_stations(db: Session, query: str, limit: int = 10):
    """Search active stations by code or name prefix/substring."""
    term = query.strip()
    if not term:
        return []
    pattern = f"%{term}%"
    return (
        db.query(Station)
        .filter(
            Station.is_active.is_(True),
            or_(
                Station.station_code.ilike(pattern),
                Station.station_name.ilike(pattern),
            ),
        )
        .order_by(Station.station_code)
        .limit(limit)
        .all()
    )


def create_station(db: Session, station_data: StationCreate) -> Station:
    """Create a new station (admin only)."""
    existing = db.query(Station).filter(Station.station_code == station_data.station_code).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Station code already exists",
        )

    db_station = Station(**station_data.model_dump())
    db.add(db_station)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Station code already exists") from exc
    db.refresh(db_station)
    return db_station


def update_station(db: Session, station_code: str, station_data: StationUpdate) -> Station | None:
    """Update station details (admin only)."""
    station = db.query(Station).filter(Station.station_code == station_code.strip().upper()).first()
    if not station:
        return None

    update_data = station_data.model_dump(exclude_unset=True)
    if any(update_data.get(k, True) is None for k in ("station_name", "is_active")):
        raise HTTPException(422, "Station name and active status cannot be null")
    for field, value in update_data.items():
        setattr(station, field, value)

    db.commit()
    db.refresh(station)
    return station