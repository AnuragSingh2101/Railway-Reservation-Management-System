#!/usr/bin/env python3
"""
Main FastAPI application for Railway Reservation Management System.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, Depends, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.database import engine, Base, get_db
from app.models import saved_passenger  # noqa: F401 - register table for create_all
from app.routers import auth_router, station_router, train_router, booking_router, admin_router
from app.services.booking_service import availability_snapshot
from app.core.config import SEAT_CAPACITIES


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    # create_all skips new indexes on tables present in existing catalogues.
    for table in ("bookings", "train_routes"):
        for index in Base.metadata.tables[table].indexes:
            if len(index.columns) > 1:
                index.create(bind=engine, checkfirst=True)
    try:
        yield
    finally:
        engine.dispose()


# Create FastAPI app
app = FastAPI(
    lifespan=lifespan,
    title="Railway Reservation Management System",
    description="A railway ticket booking and reservation system for academic demonstration",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

@app.middleware("http")
async def response_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Keep credentials and passenger details out of validation responses.
    errors = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.mount("/ui", StaticFiles(directory=Path(__file__).resolve().parents[2] / "frontend", html=True), name="ui")

# Include routers
app.include_router(auth_router.router)
app.include_router(station_router.router)
app.include_router(train_router.router)
app.include_router(booking_router.router)
app.include_router(admin_router.router)


@app.get("/")
def root():
    """Root endpoint."""
    return {
        "message": "Railway Reservation Management System API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/api/availability", tags=["Availability"])
def get_availability(
    train_id: int = Query(..., description="Train ID"),
    journey_date: str = Query(..., description="Journey date (YYYY-MM-DD)"),
    travel_class: str = Query(..., description="Travel class: " + ", ".join(SEAT_CAPACITIES)),
    db: Session = Depends(get_db),
):
    """Public simulated seat availability check by train, date, and class."""
    return availability_snapshot(db, train_id, journey_date, travel_class)
