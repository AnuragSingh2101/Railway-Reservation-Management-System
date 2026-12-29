#!/usr/bin/env python3
"""
Train service - search trains, get schedules, route information.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, aliased
from app.models.booking import Booking
from app.models.seat_inventory import SeatInventory
from app.models.train import Train
from app.models.train_route import TrainRoute
from app.models.station import Station
from app.schemas.train import TrainCreate, TrainUpdate
from fastapi import HTTPException, status


def get_all_trains(db: Session, skip: int = 0, limit: int = 100, *,
                    include_inactive: bool = False):
    query = db.query(Train)
    if not include_inactive:
        query = query.filter(Train.is_active.is_(True))
    return query.order_by(Train.id).offset(skip).limit(limit).all()


def get_train_by_id(db: Session, train_id: int) -> Train | None:
    """Get a train by ID with its routes."""
    return (
        db.query(Train)
        .options(joinedload(Train.routes).joinedload(TrainRoute.station))
        .filter(Train.id == train_id, Train.is_active.is_(True))
        .first()
    )


def get_train_by_number(db: Session, train_number: str) -> Train | None:
    """Get a train by train number."""
    return db.query(Train).filter(Train.train_number == train_number).first()


def search_trains(
    db: Session,
    source_code: str,
    dest_code: str,
):
    """
    Search trains between source and destination stations using a single SQL self-join.
    Verifies the train visits source before destination (src_route.stop_number < dst_route.stop_number).
    """
    if source_code == dest_code:
        raise HTTPException(400, "Choose two different stations")
    src_route = aliased(TrainRoute)
    dst_route = aliased(TrainRoute)
    src_station = aliased(Station)
    dst_station = aliased(Station)

    rows = (
        db.query(Train, src_route, dst_route)
        .join(src_route, src_route.train_id == Train.id)
        .join(src_station, src_station.id == src_route.station_id)
        .join(dst_route, dst_route.train_id == Train.id)
        .join(dst_station, dst_station.id == dst_route.station_id)
        .filter(
            Train.is_active.is_(True),
            src_station.is_active.is_(True),
            dst_station.is_active.is_(True),
            src_station.station_code == source_code,
            dst_station.station_code == dest_code,
            src_route.stop_number < dst_route.stop_number,
        )
        .order_by(Train.id, src_route.stop_number, dst_route.stop_number)
        .all()
    )

    # A circular schedule can visit one station more than once.
    matches = {}
    for train, source, destination in rows:
        matches.setdefault(train.id, {
            "train": train, "source_stop": source, "dest_stop": destination,
        })
    return list(matches.values())


def get_train_schedule(db: Session, train_id: int):
    """Get the full schedule/route for a train."""
    train = get_train_by_id(db, train_id)
    if not train:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Train not found",
        )
    return train


def create_train(db: Session, train_data: TrainCreate) -> Train:
    """Create a new train (admin only)."""
    # Check if train number already exists
    existing = db.query(Train).filter(Train.train_number == train_data.train_number).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Train number already exists",
        )

    db_train = Train(**train_data.model_dump())
    endpoints = [train_data.from_station_code, train_data.to_station_code]
    stations = {s.station_code: s for s in db.query(Station).filter(
        Station.is_active.is_(True), Station.station_code.in_(endpoints)
    )}
    if len(stations) != 2:
        raise HTTPException(400, "Choose two distinct active stations")
    db_train.from_station_name = stations[endpoints[0]].station_name
    db_train.to_station_name = stations[endpoints[1]].station_name
    db_train.routes = [TrainRoute(station=stations[code], stop_number=i)
                       for i, code in enumerate(endpoints, 1)]
    db.add(db_train)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Train number already exists") from exc
    db.refresh(db_train)
    return db_train


def update_train(db: Session, train_id: int, train_data: TrainUpdate) -> Train | None:
    """Update train details (admin only)."""
    train = db.query(Train).filter(Train.id == train_id).first()
    if not train:
        return None

    update_data = train_data.model_dump(exclude_unset=True)
    if any(update_data.get(field, True) is None for field in
           ("train_name", "from_station_code", "to_station_code", "is_active")):
        raise HTTPException(422, "Required train fields cannot be null")
    if {"from_station_code", "to_station_code"} & update_data.keys():
        endpoints = [update_data.get("from_station_code", train.from_station_code),
                     update_data.get("to_station_code", train.to_station_code)]
        stations = {s.station_code: s for s in db.query(Station).filter(
            Station.is_active.is_(True), Station.station_code.in_(endpoints)
        )}
        if len(stations) != 2:
            raise HTTPException(400, "Choose two distinct active stations")
        stops = sorted(train.routes, key=lambda r: r.stop_number)
        if len(stops) < 2:
            raise HTTPException(409, "Train requires a complete schedule")
        if endpoints != [stops[0].station.station_code, stops[-1].station.station_code]:
            if db.query(Booking.id).filter_by(train_id=train_id).first():
                raise HTTPException(409, "Cannot change endpoints of a booked train")
            if any(stop.station.station_code in endpoints for stop in stops[1:-1]):
                raise HTTPException(409, "Endpoint is already an intermediate stop")
            stops[0].station, stops[-1].station = [stations[c] for c in endpoints]
            update_data["from_station_name"] = stations[endpoints[0]].station_name
            update_data["to_station_name"] = stations[endpoints[1]].station_name
    for field, value in update_data.items():
        setattr(train, field, value)

    db.commit()
    db.refresh(train)
    return train


def delete_train(db: Session, train_id: int) -> bool:
    """Delete a train (admin only). Returns True if deleted."""
    train = db.query(Train).filter(Train.id == train_id).first()
    if not train:
        return False

    # Check if there are any bookings for this train
    has_bookings = db.query(Booking).filter(Booking.train_id == train_id).first()
    if has_bookings:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete train with existing bookings",
        )

    db.query(SeatInventory).filter_by(train_id=train_id).delete()
    db.delete(train)
    db.commit()
    return True