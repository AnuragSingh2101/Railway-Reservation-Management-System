#!/usr/bin/env python3
"""
Phase 3: Data Import Script
Railway Reservation Management System

Imports cleaned data from data/processed/ into the SQLite database.
Seat inventory is initialized on first booking.
"""

import json
import sys
from pathlib import Path

# Add backend to path so we can import app modules
backend_dir = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from sqlalchemy import insert, select
from app.database import SessionLocal, engine, Base
from app.models.station import Station
from app.models.train import Train
from app.models.train_route import TrainRoute
from app.models.seat_inventory import SeatInventory  # Register the inventory table
from app.models.user import User
from app.models.booking import Booking
from app.models.passenger import Passenger



DATA_DIR = Path(__file__).parent.parent / "data" / "processed"


def load_json(filepath: Path):
    """Load a JSON file and return its contents."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def import_stations(db, stations_data):
    """Import stations into the database."""
    count = 0
    for s in stations_data:
        station = Station(
            station_code=s["station_code"],
            station_name=s["station_name"],
            state=s.get("state"),
            railway_zone=s.get("railway_zone"),
            latitude=s.get("latitude"),
            longitude=s.get("longitude"),
        )
        db.add(station)
        count += 1
    db.flush()
    print(f"  Imported {count} stations")
    return count


def import_trains(db, trains_data):
    """Import trains into the database and return train_number -> id mapping."""
    if trains_data:
        db.execute(insert(Train), trains_data)
    train_map = {number: key for number, key in db.execute(select(Train.train_number, Train.id))}
    print(f"  Imported {len(train_map)} trains")
    return train_map


def import_train_routes(db, schedules_data, train_map, station_code_map):
    """Import train routes from schedules data."""
    # Group schedules by train number
    train_schedules = {}
    for s in schedules_data:
        tn = s["train_number"]
        if tn not in train_schedules:
            train_schedules[tn] = []
        train_schedules[tn].append(s)

    count = 0
    skipped = 0
    missing = set()
    batch = []
    for tn, routes in train_schedules.items():
        train_id = train_map.get(tn)
        if not train_id:
            missing.add(("train", tn))
            skipped += len(routes)
            continue

        # Use recorded time within each day. Unknown times sort after known stops.
        routes.sort(key=lambda r: (
            r.get("day", 1),
            r.get("arrival_time") or r.get("departure_time") or "99:99:99",
        ))

        stop_num = 1
        for route in routes:
            station_code = route.get("station_code")
            station_id = station_code_map.get(station_code)
            if not station_id:
                missing.add(("station", station_code))
                skipped += 1
                continue

            train_route = dict(
                train_id=train_id,
                station_id=station_id,
                stop_number=stop_num,
                arrival_time=route.get("arrival_time"),
                departure_time=route.get("departure_time"),
                arrival_day=route.get("day", 1),
                departure_day=route.get("day", 1),
            )
            batch.append(train_route)
            if len(batch) >= 2000:
                db.execute(insert(TrainRoute), batch)
                batch.clear()
            stop_num += 1
            count += 1

    if batch:
        db.execute(insert(TrainRoute), batch)
    print(f"  Imported {count} train routes")
    print(f"  Skipped {skipped} routes (missing train or station)")
    for kind, value in sorted(missing, key=str):
        print(f"  Missing {kind}: {value!r}")
    return count


def main():
    """Main import entry point."""
    print("=" * 70)
    print("RAILWAY RESERVATION SYSTEM - DATA IMPORT")
    print("=" * 70)

    # Load cleaned data
    print("\n[1/5] Loading cleaned data...")
    stations_data = load_json(DATA_DIR / "stations.json")
    trains_data = load_json(DATA_DIR / "trains.json")
    schedules_data = load_json(DATA_DIR / "schedules.json")

    print(f"  Stations: {len(stations_data)}")
    print(f"  Trains: {len(trains_data)}")
    print(f"  Schedules: {len(schedules_data)}")

    # Create database tables
    print("\n[2/5] Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("  Database tables created")

    # Import data
    db = SessionLocal()
    try:
        if db.query(Station.id).first() or db.query(Train.id).first():
            raise RuntimeError("Import requires an empty database")
        print("\n[3/5] Importing stations...")
        import_stations(db, stations_data)

        print("\n[4/5] Importing trains...")
        train_map = import_trains(db, trains_data)

        # Build station code -> id map
        station_code_map = {code: key for code, key in db.execute(select(Station.station_code, Station.id))}

        print("\n[5/5] Importing train routes...")
        imported = import_train_routes(db, schedules_data, train_map, station_code_map)
        if imported != len(schedules_data):
            raise ValueError("Re-run cleaning to resolve missing station or train references")

        db.commit()

    finally:
        db.close()

    print("\n" + "=" * 70)
    print("IMPORT COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()