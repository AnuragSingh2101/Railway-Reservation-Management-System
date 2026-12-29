#!/usr/bin/env python3
"""
Booking routes: create booking, get my bookings, PNR enquiry, cancel booking, availability check.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.booking import (
    BookingCreate,
    BookingResponse,
    BookingCancelResponse,
    PNREnquiryResponse,
    PassengerResponse,
)
from app.services.booking_service import (
    create_booking,
    get_booking_by_pnr,
    get_user_bookings,
    cancel_booking,
    get_all_bookings,
    availability_snapshot,
)
from app.core.dependencies import get_current_user, get_current_admin_user
from app.models.user import User

router = APIRouter(prefix="/api/bookings", tags=["Bookings"])


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
def create_booking_endpoint(
    booking_data: BookingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Book a railway ticket."""
    return create_booking(db, current_user.id, booking_data)


@router.get("/my", response_model=List[BookingResponse])
def get_my_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all bookings for the current user."""
    return get_user_bookings(db, current_user.id)


@router.get("/pnr/{pnr}", response_model=PNREnquiryResponse)
def pnr_enquiry(
    pnr: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get booking details by PNR number."""
    booking = get_booking_by_pnr(db, pnr, user_id=current_user.id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    return _build_pnr_response(booking)


@router.post("/{booking_id}/cancel", response_model=BookingCancelResponse)
def cancel_booking_endpoint(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Cancel a booking."""
    booking = cancel_booking(db, booking_id, current_user.id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    return BookingCancelResponse(
        booking_id=booking.id,
        pnr=booking.pnr,
        booking_status=booking.booking_status,
        message="Booking cancelled successfully",
    )


@router.get("/availability", dependencies=[Depends(get_current_user)])
def check_availability(
    train_id: int = Query(..., description="Train ID"),
    journey_date: str = Query(..., description="Journey date (YYYY-MM-DD)"),
    travel_class: str = Query(..., description="Travel class"),
    db: Session = Depends(get_db),
):
    """Check seat availability for a train on a given date and class."""
    return availability_snapshot(db, train_id, journey_date, travel_class)


# Admin routes - view all bookings
@router.get("/all", response_model=List[BookingResponse], tags=["Admin"])
def admin_get_all_bookings(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Get all bookings (admin only)."""
    return get_all_bookings(db, skip=skip, limit=limit)


def _build_pnr_response(booking) -> PNREnquiryResponse:
    """Build PNR enquiry response from booking object."""
    passengers = [
        PassengerResponse(
            id=p.id,
            passenger_name=p.passenger_name,
            age=p.age,
            gender=p.gender,
            seat_number=p.seat_number,
        )
        for p in booking.passengers
    ]

    return PNREnquiryResponse(
        pnr=booking.pnr,
        booking_status=booking.booking_status,
        train_number=booking.train.train_number if booking.train else "",
        train_name=booking.train.train_name if booking.train else "",
        source_station=booking.source_station.station_name if booking.source_station else "",
        destination_station=booking.destination_station.station_name if booking.destination_station else "",
        journey_date=booking.journey_date,
        travel_class=booking.travel_class,
        total_passengers=booking.total_passengers,
        total_fare=float(booking.total_fare) if booking.total_fare else 0.0,
        passengers=passengers,
    )