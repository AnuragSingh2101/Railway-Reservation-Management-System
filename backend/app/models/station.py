#!/usr/bin/env python3
"""
Station model.
"""

from sqlalchemy import Column, Integer, String, Float, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class Station(Base):
    __tablename__ = "stations"

    id = Column(Integer, primary_key=True, index=True)
    station_code = Column(String(10), unique=True, index=True, nullable=False)
    station_name = Column(String(200), nullable=False)
    state = Column(String(100), nullable=True)
    railway_zone = Column(String(50), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Relationships
    train_routes = relationship("TrainRoute", back_populates="station")

    def __repr__(self):
        return f"<Station(code={self.station_code}, name={self.station_name})>"