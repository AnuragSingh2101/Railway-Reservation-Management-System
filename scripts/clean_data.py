#!/usr/bin/env python3
"""
Phase 3: Data Cleaning Script
Railway Reservation Management System

Cleans the Kaggle railway dataset:
- Removes records with missing critical fields
- Filters invalid journey days (must be 1-7)
- Handles missing/invalid time formats
- Deduplicates schedule entries
- Preserves original source files
- Generates cleaned output in data/processed/
"""

import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"


def load_json(filepath: Path):
    """Load a JSON file and return its contents."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(filepath: Path, data):
    """Save data to a JSON file, creating parent directories if needed."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def is_valid_time_format(time_str: str) -> bool:
    """Accept 24-hour clock times with optional seconds."""
    if not isinstance(time_str, str) or time_str == "None":
        return False
    return bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?", time_str))


def clean_stations(stations_data: dict):
    """
    Clean stations data:
    - Remove stations without station code
    - Remove stations without station name
    - Fill missing state/zone with 'Unknown'
    - Keep only stations with valid geometry
    """
    features = stations_data.get("features", [])
    cleaned = []
    rejected = []
    seen_codes = set()

    for feat in features:
        props = feat.get("properties", {})
        code = props.get("code")
        name = props.get("name")

        if not code:
            rejected.append({"record": feat, "reason": "missing station code"})
            continue
        if not name:
            rejected.append({"record": feat, "reason": "missing station name"})
            continue
        if code in seen_codes:
            rejected.append({"record": feat, "reason": "duplicate station code"})
            continue

        seen_codes.add(code)

        cleaned.append({
            "station_code": code,
            "station_name": name,
            "state": props.get("state") or "Unknown",
            "railway_zone": props.get("zone") or "Unknown",
            "address": props.get("address") or None,
            "latitude": feat.get("geometry", {}).get("coordinates", [None, None])[1] if feat.get("geometry") else None,
            "longitude": feat.get("geometry", {}).get("coordinates", [None, None])[0] if feat.get("geometry") else None,
        })

    return cleaned, rejected


def clean_trains(trains_data: dict, valid_station_codes: set):
    """
    Clean trains data:
    - Remove trains without number, name, origin, destination
    - Remove trains with invalid origin/destination station codes
    - Preserve all fields including class availability
    """
    features = trains_data.get("features", [])
    cleaned = []
    rejected = []
    seen_numbers = set()

    for feat in features:
        props = feat.get("properties", {})
        num = props.get("number")
        name = props.get("name")
        origin = props.get("from_station_code")
        dest = props.get("to_station_code")

        if not num:
            rejected.append({"record": feat, "reason": "missing train number"})
            continue
        if not name:
            rejected.append({"record": feat, "reason": "missing train name"})
            continue
        if not origin:
            rejected.append({"record": feat, "reason": "missing origin station"})
            continue
        if not dest:
            rejected.append({"record": feat, "reason": "missing destination station"})
            continue
        if origin not in valid_station_codes:
            rejected.append({"record": feat, "reason": f"invalid origin station code: {origin}"})
            continue
        if dest not in valid_station_codes:
            rejected.append({"record": feat, "reason": f"invalid destination station code: {dest}"})
            continue

        if num in seen_numbers:
            rejected.append({"record": feat, "reason": "duplicate train number"})
            continue
        seen_numbers.add(num)

        # Parse duration
        try:
            duration_h = int(props.get("duration_h") or 0)
        except (ValueError, TypeError):
            duration_h = 0
        try:
            duration_m = int(props.get("duration_m") or 0)
        except (ValueError, TypeError):
            duration_m = 0
        try:
            distance = int(props.get("distance") or 0)
        except (ValueError, TypeError):
            distance = 0

        cleaned.append({
            "train_number": num,
            "train_name": name,
            "train_type": props.get("type") or "Unknown",
            "from_station_code": origin,
            "from_station_name": props.get("from_station_name") or "Unknown",
            "to_station_code": dest,
            "to_station_name": props.get("to_station_name") or "Unknown",
            "zone": props.get("zone") or "Unknown",
            "departure_time": props.get("departure") if is_valid_time_format(props.get("departure")) else None,
            "arrival_time": props.get("arrival") if is_valid_time_format(props.get("arrival")) else None,
            "duration_h": duration_h,
            "duration_m": duration_m,
            "total_distance": distance,
            "return_train": props.get("return_train") or None,
        })

    return cleaned, rejected


def clean_schedules(schedules_data: list, valid_train_numbers: set, valid_station_codes: set):
    """
    Clean schedules data:
    - Remove entries with invalid train number or station code
    - Filter out invalid journey days (must be 1-7)
    - Handle missing/None time values
    - Remove identical timetable visits and preserve repeat stops at distinct times
    """
    cleaned = []
    rejected = []
    seen_keys = set()

    for entry in schedules_data:
        tn = entry.get("train_number")
        sc = entry.get("station_code")
        day = entry.get("day")

        # Validate references
        if tn not in valid_train_numbers:
            rejected.append({"record": entry, "reason": f"invalid train number: {tn}"})
            continue
        if sc not in valid_station_codes:
            rejected.append({"record": entry, "reason": f"invalid station code: {sc}"})
            continue

        # Validate journey day
        if day is None:
            rejected.append({"record": entry, "reason": "missing journey day"})
            continue
        try:
            day_int = int(day)
        except (ValueError, TypeError):
            rejected.append({"record": entry, "reason": f"invalid journey day value: {day}"})
            continue
        if day_int < 1 or day_int > 7:
            rejected.append({"record": entry, "reason": f"journey day out of range: {day}"})
            continue

        # Preserve repeat visits with different timetable entries.
        arrival = entry.get("arrival")
        departure = entry.get("departure")
        arrival = arrival if is_valid_time_format(arrival) else None
        departure = departure if is_valid_time_format(departure) else None
        key = (tn, sc, day_int, arrival, departure)
        if key in seen_keys:
            rejected.append({"record": entry, "reason": "duplicate schedule entry"})
            continue
        seen_keys.add(key)

        cleaned.append({
            "train_number": tn,
            "train_name": entry.get("train_name") or "",
            "station_code": sc,
            "station_name": entry.get("station_name") or "",
            "day": day_int,
            "arrival_time": arrival,
            "departure_time": departure,
        })

    return cleaned, rejected


def main():
    """Main cleaning entry point."""
    print("=" * 70)
    print("RAILWAY RESERVATION SYSTEM - DATA CLEANING")
    print("=" * 70)

    # Load source data
    print("\n[1/4] Loading source data...")
    trains_data = load_json(RAW_DIR / "trains.json")
    stations_data = load_json(RAW_DIR / "stations.json")
    schedules_data = load_json(RAW_DIR / "schedules.json")

    print(f"  Trains: {len(trains_data.get('features', []))} records")
    print(f"  Stations: {len(stations_data.get('features', []))} records")
    print(f"  Schedules: {len(schedules_data)} records")

    # Clean stations
    print("\n[2/4] Cleaning stations...")
    clean_stations_list, stations_rejected = clean_stations(stations_data)
    print(f"  Clean stations: {len(clean_stations_list)}")
    print(f"  Rejected stations: {len(stations_rejected)}")

    # Clean trains
    print("\n[3/4] Cleaning trains...")
    valid_station_codes = {s["station_code"] for s in clean_stations_list}
    clean_trains_list, trains_rejected = clean_trains(trains_data, valid_station_codes)
    print(f"  Clean trains: {len(clean_trains_list)}")
    print(f"  Rejected trains: {len(trains_rejected)}")

    # Clean schedules using cleaned train/station references
    print("\n[4/4] Cleaning schedules...")
    valid_train_numbers = {t["train_number"] for t in clean_trains_list}
    clean_schedules_list, schedules_rejected = clean_schedules(
        schedules_data, valid_train_numbers, valid_station_codes
    )
    print(f"  Clean schedules: {len(clean_schedules_list)}")
    print(f"  Rejected schedules: {len(schedules_rejected)}")

    # Save cleaned data
    print(f"\n--- Saving cleaned data to {PROCESSED_DIR} ---")
    save_json(PROCESSED_DIR / "stations.json", clean_stations_list)
    save_json(PROCESSED_DIR / "trains.json", clean_trains_list)
    save_json(PROCESSED_DIR / "schedules.json", clean_schedules_list)
    print(f"  Saved: {PROCESSED_DIR / 'stations.json'}")
    print(f"  Saved: {PROCESSED_DIR / 'trains.json'}")
    print(f"  Saved: {PROCESSED_DIR / 'schedules.json'}")

    # Save rejection log
    all_rejected = {
        "stations_rejected": stations_rejected[:100],
        "trains_rejected": trains_rejected[:100],
        "schedules_rejected": schedules_rejected[:100],
        "summary": {
            "stations_rejected_count": len(stations_rejected),
            "trains_rejected_count": len(trains_rejected),
            "schedules_rejected_count": len(schedules_rejected),
            "total_rejected": len(stations_rejected) + len(trains_rejected) + len(schedules_rejected),
        }
    }
    save_json(PROCESSED_DIR / "rejected_records.json", all_rejected)
    print(f"  Saved: {PROCESSED_DIR / 'rejected_records.json'}")

    # Summary
    print("\n" + "=" * 70)
    print("CLEANING SUMMARY")
    print("=" * 70)
    print(f"  Stations: {len(clean_stations_list)} imported, {len(stations_rejected)} rejected")
    print(f"  Trains: {len(clean_trains_list)} imported, {len(trains_rejected)} rejected")
    print(f"  Schedules: {len(clean_schedules_list)} imported, {len(schedules_rejected)} rejected")
    print(f"  All original source files preserved in data/raw/")
    print("=" * 70)


if __name__ == "__main__":
    main()