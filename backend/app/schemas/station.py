#!/usr/bin/env python3
"""
Station schemas.
"""

from pydantic import BaseModel, Field
from typing import Optional


class StationBase(BaseModel):
    station_code: str = Field(..., min_length=1, max_length=10)
    station_name: str = Field(..., min_length=1, max_length=200)
    state: Optional[str] = None
    railway_zone: Optional[str] = None
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)


class StationCreate(StationBase):
    model_config = {"str_strip_whitespace": True}
    station_code: str = Field(min_length=1, max_length=10, pattern="^[A-Z0-9-]+$")


class StationUpdate(BaseModel):
    station_name: Optional[str] = Field(None, min_length=1, max_length=200)
    state: Optional[str] = None
    railway_zone: Optional[str] = None
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    is_active: Optional[bool] = None


class StationResponse(StationBase):
    id: int
    is_active: bool

    model_config = {"from_attributes": True}