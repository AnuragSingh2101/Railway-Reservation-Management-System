#!/usr/bin/env python3
"""
Train route model - defines intermediate stations for each train.
"""

from sqlalchemy import Column, Integer, String, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database import Base


class TrainRoute(Base):
    __tablename__ = "train_routes"
    __table_args__ = (
        Index("ix_route_station_train_stop", "station_id", "train_id", "stop_number"),
    )

    id = Column(Integer, primary_key=True, index=True)
    train_id = Column(Integer, ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    station_id = Column(Integer, ForeignKey("stations.id", ondelete="CASCADE"), nullable=False, index=True)
    stop_number = Column(Integer, nullable=False)  # Order of stop in the route
    arrival_time = Column(String(10), nullable=True)  # HH:MM:SS
    departure_time = Column(String(10), nullable=True)  # HH:MM:SS
    arrival_day = Column(Integer, default=1)  # Day of arrival (1 = same day)
    departure_day = Column(Integer, default=1)  # Day of departure (1 = same day)

    # Relationships
    train = relationship("Train", back_populates="routes")
    station = relationship("Station", back_populates="train_routes")

    def __repr__(self):
        return f"<TrainRoute(train_id={self.train_id}, station_id={self.station_id}, stop={self.stop_number})>"