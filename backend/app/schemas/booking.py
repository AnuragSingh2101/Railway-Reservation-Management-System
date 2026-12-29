#!/usr/bin/env python3
"""
Booking schemas.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class PassengerBase(BaseModel):
    passenger_name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=1, le=120)
    gender: str = Field(..., pattern="^(Male|Female|Other)$")


class PassengerCreate(PassengerBase):
    model_config = {"str_strip_whitespace": True}


class PassengerResponse(PassengerBase):
    id: int
    seat_number: Optional[str] = None

    model_config = {"from_attributes": True}


class BookingBase(BaseModel):
    train_id: int = Field(gt=0)
    source_station_id: int = Field(gt=0)
    destination_station_id: int = Field(gt=0)
    journey_date: str  # YYYY-MM-DD
    travel_class: str
    total_passengers: int = Field(..., ge=1, le=10)


class BookingCreate(BookingBase):
    journey_date: str = Field(min_length=10, max_length=10)
    travel_class: str = Field(min_length=1, max_length=20)
    passengers: List[PassengerCreate] = Field(min_length=1, max_length=10)


class BookingResponse(BookingBase):
    id: int
    pnr: str
    user_id: int
    booking_status: str
    total_fare: float
    created_at: Optional[datetime] = None
    passengers: List[PassengerResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class BookingCancelResponse(BaseModel):
    booking_id: int
    pnr: str
    booking_status: str
    message: str


class PNREnquiryResponse(BaseModel):
    pnr: str
    booking_status: str
    train_number: str
    train_name: str
    source_station: str
    destination_station: str
    journey_date: str
    travel_class: str
    total_passengers: int
    total_fare: float
    passengers: List[PassengerResponse] = Field(default_factory=list)