#!/usr/bin/env python3
"""
Seat inventory model - tracks available seats per train, date, and class.
"""

from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint
from app.database import Base


class SeatInventory(Base):
    __tablename__ = "seat_inventory"

    id = Column(Integer, primary_key=True, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    journey_date = Column(String(20), nullable=False, index=True)  # YYYY-MM-DD
    travel_class = Column(String(20), nullable=False)
    total_seats = Column(Integer, nullable=False, default=0)
    available_seats = Column(Integer, nullable=False, default=0)

    # Prevent duplicate inventory for same train/date/class
    __table_args__ = (
        UniqueConstraint("train_id", "journey_date", "travel_class", name="uq_train_date_class"),
    )

    def __repr__(self):
        return f"<SeatInventory(train_id={self.train_id}, date={self.journey_date}, class={self.travel_class}, available={self.available_seats})>"