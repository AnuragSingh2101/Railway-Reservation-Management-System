#!/usr/bin/env python3
"""
Train model.
"""

from sqlalchemy import Column, Integer, String, Float, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class Train(Base):
    __tablename__ = "trains"

    id = Column(Integer, primary_key=True, index=True)
    train_number = Column(String(20), unique=True, index=True, nullable=False)
    train_name = Column(String(200), nullable=False)
    train_type = Column(String(50), nullable=True, default="Unknown")
    from_station_code = Column(String(10), nullable=False)
    from_station_name = Column(String(200), nullable=True)
    to_station_code = Column(String(10), nullable=False)
    to_station_name = Column(String(200), nullable=True)
    zone = Column(String(50), nullable=True)
    departure_time = Column(String(10), nullable=True)
    arrival_time = Column(String(10), nullable=True)
    duration_h = Column(Integer, default=0)
    duration_m = Column(Integer, default=0)
    total_distance = Column(Integer, default=0)
    return_train = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Relationships
    routes = relationship("TrainRoute", back_populates="train", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="train")

    def __repr__(self):
        return f"<Train(number={self.train_number}, name={self.train_name})>"