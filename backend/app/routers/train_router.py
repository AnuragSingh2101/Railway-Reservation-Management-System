#!/usr/bin/env python3
"""
Train routes: list trains, search trains, get train schedule, admin train management.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.train import TrainResponse, TrainCreate, TrainUpdate, TrainScheduleResponse
from app.services.booking_service import validate_date
from app.services.train_service import (
    get_all_trains,
    get_train_by_id,
    get_train_by_number,
    search_trains,
    get_train_schedule,
    create_train,
    update_train,
    delete_train,
)
from app.core.dependencies import get_current_user, get_current_admin_user
from app.models.user import User

router = APIRouter(prefix="/api/trains", tags=["Trains"])


@router.get("", response_model=List[TrainResponse])
def list_trains(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    """Get list of all active trains."""
    return get_all_trains(db, skip=skip, limit=limit)


@router.get("/search")
def search_trains_endpoint(
    source: str = Query(..., description="Source station code"),
    destination: str = Query(..., description="Destination station code"),
    journey_date: Optional[str] = Query(None, description="Journey date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """Search trains between source and destination stations."""
    if not source.strip() or not destination.strip():
        raise HTTPException(422, "Enter both station codes")
    if journey_date is not None:
        validate_date(journey_date)
    results = search_trains(db, source_code=source.strip().upper(),
                            dest_code=destination.strip().upper())

    if not results:
        return {"message": "No trains found", "trains": [], "count": 0}

    trains_list = []
    for result in results:
        train = result["train"]
        source_stop = result["source_stop"]
        dest_stop = result["dest_stop"]
        trains_list.append({
            "id": train.id,
            "train_number": train.train_number,
            "train_name": train.train_name,
            "train_type": train.train_type,
            "from_station_code": train.from_station_code,
            "from_station_name": train.from_station_name,
            "to_station_code": train.to_station_code,
            "to_station_name": train.to_station_name,
            "zone": train.zone,
            "duration_h": train.duration_h,
            "duration_m": train.duration_m,
            "total_distance": train.total_distance,
            "source_stop_number": source_stop.stop_number,
            "dest_stop_number": dest_stop.stop_number,
            "source_arrival": source_stop.arrival_time,
            "source_departure": source_stop.departure_time,
            "dest_arrival": dest_stop.arrival_time,
            "dest_departure": dest_stop.departure_time,
        })

    return {"trains": trains_list, "count": len(trains_list)}


@router.get("/{train_id}", response_model=TrainResponse)
def get_train(train_id: int, db: Session = Depends(get_db)):
    """Get train details by ID."""
    train = get_train_by_id(db, train_id)
    if not train:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found")
    return train


@router.get("/{train_id}/schedule", response_model=TrainScheduleResponse)
def get_train_schedule_endpoint(train_id: int, db: Session = Depends(get_db)):
    """Get the full route schedule for a train."""
    train = get_train_schedule(db, train_id)
    route_list = []
    for route in sorted(train.routes, key=lambda r: r.stop_number):
        route_list.append({
            "station_code": route.station.station_code,
            "station_name": route.station.station_name,
            "stop_number": route.stop_number,
            "arrival_time": route.arrival_time,
            "departure_time": route.departure_time,
            "arrival_day": route.arrival_day,
            "departure_day": route.departure_day,
        })
    return {
        "train_number": train.train_number,
        "train_name": train.train_name,
        "route": route_list,
    }


# Admin routes
@router.post("", response_model=TrainResponse, status_code=status.HTTP_201_CREATED)
def admin_create_train(
    train_data: TrainCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Add a new train (admin only)."""
    return create_train(db, train_data)


@router.put("/{train_id}", response_model=TrainResponse)
def admin_update_train(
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


@router.delete("/{train_id}", status_code=status.HTTP_200_OK)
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