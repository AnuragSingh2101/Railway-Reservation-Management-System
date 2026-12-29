#!/usr/bin/env python3
"""
Booking model - represents a ticket booking.
"""

from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Numeric, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_booking_inventory_status", "train_id", "journey_date", "travel_class", "booking_status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    pnr = Column(String(20), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    source_station_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    destination_station_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    journey_date = Column(String(20), nullable=False)  # YYYY-MM-DD
    travel_class = Column(String(20), nullable=False)
    total_passengers = Column(Integer, default=1, nullable=False)
    booking_status = Column(String(20), default="CONFIRMED", nullable=False)  # CONFIRMED, CANCELLED
    total_fare = Column(Numeric(10, 2), default=0.0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="bookings")
    train = relationship("Train", back_populates="bookings")
    source_station = relationship("Station", foreign_keys=[source_station_id])
    destination_station = relationship("Station", foreign_keys=[destination_station_id])
    passengers = relationship("Passenger", back_populates="booking", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Booking(pnr={self.pnr}, train_id={self.train_id}, status={self.booking_status})>"