import os
import sys
import tempfile
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# Ensure backend directory is on sys.path
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ.pop("SECRET_KEY", None)
from app.database import Base, get_db, enable_foreign_keys
from app.main import app
from app.models.station import Station
from app.models.train import Train
from app.models.train_route import TrainRoute


@pytest.fixture(scope="function")
def db_and_client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    event.listen(engine, "connect", enable_foreign_keys)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Seed minimal test data
    db = TestingSessionLocal()
    s1 = Station(station_code="NDLS", station_name="New Delhi", state="Delhi", railway_zone="NR")
    s2 = Station(station_code="KOTA", station_name="Kota Junction", state="Rajasthan", railway_zone="WCR")
    s3 = Station(station_code="MMCT", station_name="Mumbai Central", state="Maharashtra", railway_zone="WR")
    db.add_all([s1, s2, s3])
    db.commit()
    db.refresh(s1)
    db.refresh(s2)
    db.refresh(s3)

    train = Train(
        train_number="12952",
        train_name="Mumbai Rajdhani Express",
        train_type="RAJ",
        from_station_code="NDLS",
        from_station_name="New Delhi",
        to_station_code="MMCT",
        to_station_name="Mumbai Central",
        zone="WR",
        duration_h=15,
        duration_m=32,
        total_distance=1384,
    )
    db.add(train)
    db.commit()
    db.refresh(train)

    r1 = TrainRoute(train_id=train.id, station_id=s1.id, stop_number=1, departure_time="16:55", departure_day=1)
    r2 = TrainRoute(train_id=train.id, station_id=s2.id, stop_number=2, arrival_time="21:30", departure_time="21:40", arrival_day=1, departure_day=1)
    r3 = TrainRoute(train_id=train.id, station_id=s3.id, stop_number=3, arrival_time="08:35", arrival_day=2)
    db.add_all([r1, r2, r3])
    db.commit()

    try:
        with TestClient(app) as client:
            yield db, client, train
    finally:
        db.close()
        app.dependency_overrides.clear()
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)
