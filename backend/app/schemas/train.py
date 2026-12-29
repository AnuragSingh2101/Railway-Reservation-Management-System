#!/usr/bin/env python3
"""
Train schemas.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import time


class TrainBase(BaseModel):
    train_number: str = Field(..., min_length=1, max_length=20)
    train_name: str = Field(..., min_length=1, max_length=200)
    train_type: Optional[str] = "Unknown"
    from_station_code: str
    from_station_name: Optional[str] = None
    to_station_code: str
    to_station_name: Optional[str] = None
    zone: Optional[str] = None
    departure_time: Optional[str] = None
    arrival_time: Optional[str] = None
    duration_h: Optional[int] = Field(0, ge=0)
    duration_m: Optional[int] = Field(0, ge=0, le=59)
    total_distance: Optional[int] = Field(0, ge=0)
    return_train: Optional[str] = None


class TrainCreate(TrainBase):
    model_config = {"str_strip_whitespace": True}


class TrainUpdate(BaseModel):
    train_name: Optional[str] = Field(None, min_length=1, max_length=200)
    train_type: Optional[str] = None
    from_station_code: Optional[str] = None
    from_station_name: Optional[str] = None
    to_station_code: Optional[str] = None
    to_station_name: Optional[str] = None
    zone: Optional[str] = None
    departure_time: Optional[str] = None
    arrival_time: Optional[str] = None
    duration_h: Optional[int] = Field(None, ge=0)
    duration_m: Optional[int] = Field(None, ge=0, le=59)
    total_distance: Optional[int] = Field(None, ge=0)
    return_train: Optional[str] = None
    is_active: Optional[bool] = None


class TrainResponse(TrainBase):
    id: int
    is_active: bool

    model_config = {"from_attributes": True}


class TrainRouteBase(BaseModel):
    station_code: str
    station_name: str
    stop_number: int
    arrival_time: Optional[str] = None
    departure_time: Optional[str] = None
    arrival_day: Optional[int] = 1
    departure_day: Optional[int] = 1


class TrainScheduleResponse(BaseModel):
    train_number: str
    train_name: str
    route: List[TrainRouteBase]