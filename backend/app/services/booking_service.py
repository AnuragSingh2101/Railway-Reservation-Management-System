#!/usr/bin/env python3
"""
Booking service - booking creation, cancellation, PNR enquiry, seat inventory.
"""

import secrets
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import literal, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session, joinedload

from app.core.config import FARES, SEAT_CAPACITIES
from app.models.booking import Booking
from app.models.passenger import Passenger
from app.models.seat_inventory import SeatInventory
from app.models.train import Train
from app.models.train_route import TrainRoute
from app.models.station import Station
from app.schemas.booking import BookingCreate


def generate_pnr() -> str:
    """Generate a candidate 10-digit PNR number."""
    return "".join(secrets.choice("0123456789") for _ in range(10))


def validate_date(journey_date: str):
    try:
        day = date.fromisoformat(journey_date)
    except ValueError:
        raise HTTPException(422, "Expected YYYY-MM-DD")
    if day.isoformat() != journey_date or day < date.today():
        raise HTTPException(422, "Select today or a future journey date")


def get_inventory(db: Session, train_id: int, journey_date: str, travel_class: str,
                  *, reserve: bool = False) -> SeatInventory:
    validate_date(journey_date)
    if travel_class not in SEAT_CAPACITIES:
        raise HTTPException(400, "Invalid travel class")
    key = dict(train_id=train_id, journey_date=journey_date, travel_class=travel_class)
    capacity = SEAT_CAPACITIES[travel_class]
    defaults = dict(**key, total_seats=capacity, available_seats=capacity)
    active = select(Train.id).where(Train.id == train_id, Train.is_active.is_(True))
    if reserve:
        # SQLite serializes this write even when the inventory already exists.
        initial = active.add_columns(literal(journey_date), literal(travel_class),
                                     literal(capacity), literal(capacity))
        db.execute(insert(SeatInventory).from_select(
            ["train_id", "journey_date", "travel_class", "total_seats", "available_seats"],
            initial,
        ).on_conflict_do_nothing(index_elements=list(key)))
    if db.scalar(active) is None:
        db.rollback()
        raise HTTPException(404, "Train not found")
    inventory = db.query(SeatInventory).filter_by(**key).first()
    if reserve and inventory is None:
        db.rollback()
        raise HTTPException(409, "Unable to reserve inventory")
    return inventory or SeatInventory(**defaults)


def availability_snapshot(db: Session, train_id: int, journey_date: str, travel_class: str):
    inventory = get_inventory(db, train_id, journey_date, travel_class)
    return {
        "train_id": train_id,
        "journey_date": journey_date,
        "travel_class": travel_class,
        "available": inventory.available_seats > 0,
        "available_seats": inventory.available_seats,
        "total_seats": inventory.total_seats,
    }


def create_booking(db: Session, user_id: int, booking_data: BookingCreate) -> Booking:
    """
    Create a new booking with seat inventory check.
    Uses database transaction for safety.
    """
    if len(booking_data.passengers) != booking_data.total_passengers:
        raise HTTPException(400, "Passenger count mismatch")

    inventory = get_inventory(db, booking_data.train_id, booking_data.journey_date,
                              booking_data.travel_class, reserve=True)
    source = booking_data.source_station_id
    destination = booking_data.destination_station_id
    stops = (db.query(TrainRoute.station_id, TrainRoute.stop_number)
             .join(Station, Station.id == TrainRoute.station_id)
             .filter(TrainRoute.train_id == booking_data.train_id,
                     Station.is_active.is_(True),
                     Station.id.in_([source, destination])).all())
    departures = [number for station, number in stops if station == source]
    arrivals = [number for station, number in stops if station == destination]
    if source == destination or not departures or not arrivals or min(departures) >= max(arrivals):
        db.rollback()
        raise HTTPException(400, "Select two active stops in journey order")
    update_stmt = (
        update(SeatInventory)
        .where(
            SeatInventory.id == inventory.id,
            SeatInventory.available_seats >= booking_data.total_passengers,
        )
        .values(available_seats=SeatInventory.available_seats - booking_data.total_passengers)
    )
    result = db.execute(update_stmt)
    if result.rowcount == 1:
        booking_status = "CONFIRMED"
        occupied = set(db.scalars(
            select(Passenger.seat_number).join(Booking).filter_by(
                train_id=inventory.train_id, journey_date=inventory.journey_date,
                travel_class=inventory.travel_class, booking_status="CONFIRMED"
            )
        ))
        prefix = booking_data.travel_class[:2].upper()
        free = [f"{prefix}-{n}" for n in range(1, inventory.total_seats + 1)
                if f"{prefix}-{n}" not in occupied]
        if len(free) < booking_data.total_passengers:
            db.rollback()
            raise HTTPException(409, "Seat allocation conflict")
    elif inventory.available_seats == 0:
        rac_count = db.query(Booking.id).filter_by(
            train_id=inventory.train_id,
            journey_date=inventory.journey_date,
            travel_class=inventory.travel_class,
            booking_status="RAC",
        ).count()
        if rac_count < 5:
            booking_status = "RAC"
            free = [f"RAC-{rac_count + i + 1}" for i in range(booking_data.total_passengers)]
        else:
            wl_count = db.query(Booking.id).filter_by(
                train_id=inventory.train_id,
                journey_date=inventory.journey_date,
                travel_class=inventory.travel_class,
                booking_status="WL",
            ).count()
            booking_status = "WL"
            free = [f"WL-{wl_count + i + 1}" for i in range(booking_data.total_passengers)]
    else:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insufficient seats available",
        )

    # Generate unique PNR
    pnr = generate_pnr()
    while db.query(Booking.id).filter(Booking.pnr == pnr).first():
        pnr = generate_pnr()

    # Calculate fare (simplified: base fare per passenger)
    total_fare = FARES[booking_data.travel_class] * booking_data.total_passengers

    # Create booking
    db_booking = Booking(
        pnr=pnr,
        user_id=user_id,
        train_id=booking_data.train_id,
        source_station_id=booking_data.source_station_id,
        destination_station_id=booking_data.destination_station_id,
        journey_date=booking_data.journey_date,
        travel_class=booking_data.travel_class,
        total_passengers=booking_data.total_passengers,
        booking_status=booking_status,
        total_fare=total_fare,
    )
    db.add(db_booking)
    db.flush()  # Get booking ID

    for seat_number, passenger_data in zip(free, booking_data.passengers):
        db_passenger = Passenger(
            booking_id=db_booking.id,
            passenger_name=passenger_data.passenger_name,
            age=passenger_data.age,
            gender=passenger_data.gender,
            seat_number=seat_number,
        )
        db.add(db_passenger)

    db.commit()
    db.refresh(db_booking)
    return db_booking


def get_booking_by_pnr(db: Session, pnr: str, user_id: int) -> Booking | None:
    """Only the booking owner can retrieve passenger details."""
    query = db.query(Booking).options(
        joinedload(Booking.passengers),
        joinedload(Booking.train),
        joinedload(Booking.source_station),
        joinedload(Booking.destination_station),
    ).filter(Booking.pnr == pnr)

    return query.filter(Booking.user_id == user_id).first()


def get_user_bookings(db: Session, user_id: int):
    """Get all bookings for a user."""
    return (
        db.query(Booking)
        .options(
            joinedload(Booking.passengers),
        )
        .filter(Booking.user_id == user_id)
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .all()
    )


def cancel_booking(db: Session, booking_id: int, user_id: int) -> Booking | None:
    """
    Cancel a booking and restore seat inventory.
    When a CONFIRMED booking is cancelled, auto-promote the earliest RAC/WL booking.
    Only the booking owner can cancel.
    """
    booking = db.query(Booking).filter_by(id=booking_id, user_id=user_id).first()
    if not booking:
        return None
    previous_status = booking.booking_status
    if previous_status == "CANCELLED":
        raise HTTPException(400, "Booking already cancelled")

    changed = db.execute(
        update(Booking).where(
            Booking.id == booking_id, Booking.user_id == user_id,
            Booking.booking_status == previous_status,
        ).values(booking_status="CANCELLED")
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(400, "Booking already cancelled")

    if previous_status == "CONFIRMED":
        restored = db.execute(
            update(SeatInventory).where(
                SeatInventory.train_id == booking.train_id,
                SeatInventory.journey_date == booking.journey_date,
                SeatInventory.travel_class == booking.travel_class,
                SeatInventory.available_seats + booking.total_passengers <= SeatInventory.total_seats,
            ).values(available_seats=SeatInventory.available_seats + booking.total_passengers)
        )
        if restored.rowcount != 1:
            db.rollback()
            raise HTTPException(409, "Seat inventory inconsistent")

        # Auto-promote earliest RAC, then WL bookings that fit in available seats.
        inv = db.query(SeatInventory).filter_by(
            train_id=booking.train_id,
            journey_date=booking.journey_date,
            travel_class=booking.travel_class,
        ).first()
        if inv:
            candidates = (
                db.query(Booking)
                .options(joinedload(Booking.passengers))
                .filter(
                    Booking.train_id == booking.train_id,
                    Booking.journey_date == booking.journey_date,
                    Booking.travel_class == booking.travel_class,
                    Booking.booking_status.in_(["RAC", "WL"]),
                )
                .order_by(Booking.booking_status.asc(), Booking.id.asc())
                .all()
            )
            prefix = booking.travel_class[:2].upper()
            occupied = set(db.scalars(
                select(Passenger.seat_number).join(Booking).filter_by(
                    train_id=booking.train_id,
                    journey_date=booking.journey_date,
                    travel_class=booking.travel_class,
                    booking_status="CONFIRMED",
                )
            ))
            free = [f"{prefix}-{n}" for n in range(1, inv.total_seats + 1)
                    if f"{prefix}-{n}" not in occupied]
            for cand in candidates:
                if cand.total_passengers <= inv.available_seats and cand.total_passengers <= len(free):
                    cand.booking_status = "CONFIRMED"
                    for pax in cand.passengers:
                        seat = free.pop(0)
                        pax.seat_number = seat
                    inv.available_seats -= cand.total_passengers

    db.commit()
    db.refresh(booking)
    return booking


def get_all_bookings(db: Session, skip: int = 0, limit: int = 100):
    """Get all bookings (admin only)."""
    return (
        db.query(Booking)
        .options(
            joinedload(Booking.passengers),
        )
        .order_by(Booking.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )