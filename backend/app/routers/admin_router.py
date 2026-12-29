#!/usr/bin/env python3
"""
Admin routes: admin dashboard - manage trains, stations, view all bookings.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.schemas.train import TrainResponse, TrainCreate, TrainUpdate
from app.schemas.station import StationResponse, StationCreate, StationUpdate
from app.schemas.booking import BookingResponse
from app.models.booking import Booking
from app.models.station import Station
from app.models.train import Train
from app.services.train_service import (
    get_all_trains,
    create_train,
    update_train,
    delete_train,
)
from app.services.station_service import (
    get_all_stations,
    create_station,
    update_station,
)
from app.services.booking_service import get_all_bookings
from app.core.dependencies import get_current_admin_user
from app.models.user import User

router = APIRouter(prefix="/api/admin", tags=["Admin"])


# Admin train management
@router.get("/trains", response_model=List[TrainResponse])
def admin_list_trains(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Get all trains (admin only)."""
    return get_all_trains(db, skip=skip, limit=limit, include_inactive=True)


@router.post("/trains", response_model=TrainResponse, status_code=status.HTTP_201_CREATED)
def admin_add_train(
    train_data: TrainCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Add a new train (admin only)."""
    return create_train(db, train_data)


@router.put("/trains/{train_id}", response_model=TrainResponse)
def admin_edit_train(
    train_id: int,
    train_data: TrainUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Update train details (admin only)."""
    train = update_train(db, train_id, train_data)
    if not train:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found")
    return train


@router.delete("/trains/{train_id}", status_code=status.HTTP_200_OK)
def admin_delete_train(
    train_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Delete a train (admin only)."""
    success = delete_train(db, train_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found")
    return {"message": "Train deleted successfully"}


# Admin station management
@router.get("/stations", response_model=List[StationResponse])
def admin_list_stations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Get all stations (admin only)."""
    return get_all_stations(db, skip=skip, limit=limit, include_inactive=True)


@router.post("/stations", response_model=StationResponse, status_code=status.HTTP_201_CREATED)
def admin_add_station(
    station_data: StationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Add a new station (admin only)."""
    return create_station(db, station_data)


@router.put("/stations/{station_code}", response_model=StationResponse)
def admin_edit_station(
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


# Admin analytics
@router.get("/stats")
def admin_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Summary analytics for the admin dashboard."""
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_trains = db.query(func.count(Train.id)).scalar() or 0
    total_stations = db.query(func.count(Station.id)).scalar() or 0
    total_bookings = db.query(func.count(Booking.id)).scalar() or 0
    confirmed_bookings = (
        db.query(func.count(Booking.id))
        .filter(Booking.booking_status == "CONFIRMED")
        .scalar() or 0
    )
    cancelled_bookings = (
        db.query(func.count(Booking.id))
        .filter(Booking.booking_status == "CANCELLED")
        .scalar() or 0
    )
    total_revenue = (
        db.query(func.coalesce(func.sum(Booking.total_fare), 0))
        .filter(Booking.booking_status == "CONFIRMED")
        .scalar() or 0
    )

    src = aliased(Station)
    dst = aliased(Station)
    top_rows = (
        db.query(
            src.station_code.label("source"),
            dst.station_code.label("destination"),
            func.count(Booking.id).label("bookings"),
        )
        .join(src, src.id == Booking.source_station_id)
        .join(dst, dst.id == Booking.destination_station_id)
        .filter(Booking.booking_status == "CONFIRMED")
        .group_by(src.station_code, dst.station_code)
        .order_by(func.count(Booking.id).desc())
        .limit(5)
        .all()
    )

    return {
        "total_users": total_users,
        "total_trains": total_trains,
        "total_stations": total_stations,
        "total_bookings": total_bookings,
        "confirmed_bookings": confirmed_bookings,
        "cancelled_bookings": cancelled_bookings,
        "total_revenue": float(total_revenue),
        "top_routes": [
            {"source": r.source, "destination": r.destination, "bookings": r.bookings}
            for r in top_rows
        ],
    }


# Admin booking management
@router.get("/bookings", response_model=List[BookingResponse])
def admin_view_all_bookings(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """View all bookings (admin only)."""
    return get_all_bookings(db, skip=skip, limit=limit)