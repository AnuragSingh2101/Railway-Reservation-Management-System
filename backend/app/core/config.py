#!/usr/bin/env python3
"""
Application configuration.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]

# Seat inventory configuration (simulated capacities)
SEAT_CAPACITIES = {
    "Sleeper": 100,
    "3AC": 60,
    "2AC": 40,
    "1AC": 20,
    "Chair Car": 80,
}

TRAVEL_CLASSES = list(SEAT_CAPACITIES)

# Simulated fare per passenger in rupees.
FARES = {
    "Sleeper": 200,
    "3AC": 400,
    "2AC": 600,
    "1AC": 1000,
    "Chair Car": 250,
}

# Default database path
DATABASE_PATH = BASE_DIR / "backend" / "railway.db"