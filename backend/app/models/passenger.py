#!/usr/bin/env python3
"""
Passenger model - passenger details for a booking.
"""

from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Passenger(Base):
    __tablename__ = "passengers"

    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    passenger_name = Column(String(100), nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String(10), nullable=False)
    seat_number = Column(String(20), nullable=True)

    # Relationships
    booking = relationship("Booking", back_populates="passengers")

    def __repr__(self):
        return f"<Passenger(name={self.passenger_name}, seat={self.seat_number})>"