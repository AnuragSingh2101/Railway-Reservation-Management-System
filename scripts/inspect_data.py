#!/usr/bin/env python3
"""
Phase 1: Dataset Inspection Script
Railway Reservation Management System

Inspects the Kaggle railway dataset JSON files and generates a data-quality report.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data" / "raw"


def load_json(filepath: Path):
    """Load a JSON file and return its contents."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def inspect_trains(data: dict) -> dict:
    """Inspect trains.json structure and statistics."""
    features = data.get("features", [])
    stats = {
        "total_records": len(features),
        "train_numbers": [],
        "train_names": [],
        "origin_stations": [],
        "destinations": [],
        "train_types": [],
        "zones": [],
        "duration_h": [],
        "duration_m": [],
        "distance": [],
        "class_fields": {"sleeper": 0, "third_ac": 0, "second_ac": 0, "first_ac": 0, "chair_car": 0},
        "missing_fields": Counter(),
        "duplicate_train_numbers": [],
    }

    seen_train_numbers = set()
    duplicate_numbers = []

    for feat in features:
        props = feat.get("properties", {})
        geo = feat.get("geometry", {})

        # Train number
        num = props.get("number")
        if num:
            stats["train_numbers"].append(num)
            if num in seen_train_numbers:
                if num not in duplicate_numbers:
                    duplicate_numbers.append(num)
            else:
                seen_train_numbers.add(num)

        # Train name
        name = props.get("name")
        if name:
            stats["train_names"].append(name)

        # Origin/destination
        origin_code = props.get("from_station_code")
        dest_code = props.get("to_station_code")
        if origin_code:
            stats["origin_stations"].append(origin_code)
        if dest_code:
            stats["destinations"].append(dest_code)

        # Type and zone
        train_type = props.get("type")
        if train_type:
            stats["train_types"].append(train_type)
        zone = props.get("zone")
        if zone:
            stats["zones"].append(zone)

        # Duration
        dur_h = props.get("duration_h")
        if dur_h is not None:
            try:
                stats["duration_h"].append(int(dur_h))
            except (ValueError, TypeError):
                stats["duration_h"].append(dur_h)
        dur_m = props.get("duration_m")
        if dur_m is not None:
            try:
                stats["duration_m"].append(int(dur_m))
            except (ValueError, TypeError):
                stats["duration_m"].append(dur_m)

        # Distance
        distance = props.get("distance")
        if distance is not None:
            try:
                stats["distance"].append(int(distance))
            except (ValueError, TypeError):
                stats["distance"].append(distance)

        # Class fields
        for cls_field in ["sleeper", "third_ac", "second_ac", "first_ac", "chair_car"]:
            val = props.get(cls_field)
            if val is not None:
                try:
                    stats["class_fields"][cls_field] += int(val)
                except (ValueError, TypeError):
                    stats["class_fields"][cls_field] += 1

        # Track missing fields
        for key in ["number", "name", "from_station_code", "to_station_code",
                      "departure", "arrival", "duration_h", "duration_m", "distance",
                      "type", "zone"]:
            if props.get(key) is None:
                stats["missing_fields"][f"trains.{key}"] += 1

    stats["duplicate_train_numbers"] = duplicate_numbers
    return stats


def inspect_stations(data: dict) -> dict:
    """Inspect stations.json structure and statistics."""
    features = data.get("features", [])
    stats = {
        "total_records": len(features),
        "station_codes": [],
        "station_names": [],
        "states": [],
        "zones": [],
        "missing_geometry": 0,
        "missing_fields": Counter(),
    }

    seen_codes = set()
    duplicate_codes = []

    for feat in features:
        props = feat.get("properties", {})
        geo = feat.get("geometry")

        # Station code
        code = props.get("code")
        if code:
            stats["station_codes"].append(code)
            if code in seen_codes and code not in duplicate_codes:
                duplicate_codes.append(code)
            else:
                seen_codes.add(code)

        # Station name
        name = props.get("name")
        if name:
            stats["station_names"].append(name)

        # State
        state = props.get("state")
        if state:
            stats["states"].append(state)

        # Zone
        zone = props.get("zone")
        if zone:
            stats["zones"].append(zone)

        # Geometry presence
        if geo is None:
            stats["missing_geometry"] += 1

        # Track missing fields
        for key in ["code", "name", "state", "zone"]:
            if props.get(key) is None:
                stats["missing_fields"][f"stations.{key}"] += 1

    stats["duplicate_station_codes"] = duplicate_codes
    return stats


def inspect_schedules(data: list) -> dict:
    """Inspect schedules.json structure and statistics."""
    stats = {
        "total_records": len(data),
        "train_numbers": [],
        "station_codes": [],
        "arrival_times": [],
        "departure_times": [],
        "days": [],
        "missing_arrival": 0,
        "missing_departure": 0,
        "missing_day": 0,
        "invalid_day": 0,
        "missing_station_code": 0,
        "missing_train_number": 0,
        "duplicate_entries": [],
    }

    seen_keys = set()
    duplicate_entries = []

    for entry in data:
        # Train number
        train_num = entry.get("train_number")
        if train_num:
            stats["train_numbers"].append(train_num)
        else:
            stats["missing_train_number"] += 1

        # Station code
        station_code = entry.get("station_code")
        if station_code:
            stats["station_codes"].append(station_code)
        else:
            stats["missing_station_code"] += 1

        # Day
        day = entry.get("day")
        if day is not None:
            try:
                day_int = int(day)
                stats["days"].append(day_int)
                if day_int < 1 or day_int > 7:
                    stats["invalid_day"] += 1
            except (ValueError, TypeError):
                stats["invalid_day"] += 1
        else:
            stats["missing_day"] += 1

        # Arrival time
        arrival = entry.get("arrival")
        if arrival == "None" or arrival is None:
            stats["missing_arrival"] += 1
        elif arrival:
            stats["arrival_times"].append(arrival)

        # Departure time
        departure = entry.get("departure")
        if departure == "None" or departure is None:
            stats["missing_departure"] += 1
        elif departure:
            stats["departure_times"].append(departure)

        # Track duplicates
        key = (train_num, station_code, day) if train_num and station_code and day else None
        if key:
            if key in seen_keys:
                if key not in duplicate_entries:
                    duplicate_entries.append(key)
            else:
                seen_keys.add(key)

    stats["duplicate_entries"] = duplicate_entries
    return stats


def main():
    """Main inspection entry point."""
    print("=" * 70)
    print("RAILWAY RESERVATION SYSTEM - DATA INSPECTION REPORT")
    print("=" * 70)

    # 1. Inspect trains.json
    print("\n[1/3] Inspecting trains.json...")
    trains_data = load_json(DATA_DIR / "trains.json")
    trains_stats = inspect_trains(trains_data)
    print(f"   Total train records: {trains_stats['total_records']}")

    # 2. Inspect stations.json
    print("\n[2/3] Inspecting stations.json...")
    stations_data = load_json(DATA_DIR / "stations.json")
    stations_stats = inspect_stations(stations_data)
    print(f"   Total station records: {stations_stats['total_records']}")

    # 3. Inspect schedules.json
    print("\n[3/3] Inspecting schedules.json...")
    schedules_data = load_json(DATA_DIR / "schedules.json")
    schedules_stats = inspect_schedules(schedules_data)
    print(f"   Total schedule records: {schedules_stats['total_records']}")

    # === GENERATE DETAILED REPORT ===
    print("\n" + "=" * 70)
    print("DETAILED STATISTICS")
    print("=" * 70)

    print("\n--- TRAINS ---")
    print(f"  Total records: {trains_stats['total_records']}")
    print(f"  Unique train numbers: {len(set(trains_stats['train_numbers']))}")
    print(f"  Duplicate train numbers: {len(trains_stats['duplicate_train_numbers'])}")
    if trains_stats['duplicate_train_numbers']:
        print(f"  Examples: {trains_stats['duplicate_train_numbers'][:10]}")
    print(f"  Missing 'number' field: {trains_stats['missing_fields'].get('trains.number', 0)}")
    print(f"  Missing 'name' field: {trains_stats['missing_fields'].get('trains.name', 0)}")
    print(f"  Missing 'from_station_code' field: {trains_stats['missing_fields'].get('trains.from_station_code', 0)}")
    print(f"  Missing 'to_station_code' field: {trains_stats['missing_fields'].get('trains.to_station_code', 0)}")
    print(f"  Missing 'departure' field: {trains_stats['missing_fields'].get('trains.departure', 0)}")
    print(f"  Missing 'arrival' field: {trains_stats['missing_fields'].get('trains.arrival', 0)}")
    print(f"  Missing 'duration_h' field: {trains_stats['missing_fields'].get('trains.duration_h', 0)}")
    print(f"  Missing 'distance' field: {trains_stats['missing_fields'].get('trains.distance', 0)}")
    print(f"  Train types: {Counter(trains_stats['train_types'])}")
    print(f"  Zones: {Counter(trains_stats['zones'])}")
    print(f"  Duration (h) stats: min={min(trains_stats['duration_h']) if trains_stats['duration_h'] else 'N/A'}, "
          f"max={max(trains_stats['duration_h']) if trains_stats['duration_h'] else 'N/A'}")
    print(f"  Duration (m) stats: min={min(trains_stats['duration_m']) if trains_stats['duration_m'] else 'N/A'}, "
          f"max={max(trains_stats['duration_m']) if trains_stats['duration_m'] else 'N/A'}")
    print(f"  Distance stats: min={min(trains_stats['distance']) if trains_stats['distance'] else 'N/A'}, "
          f"max={max(trains_stats['distance']) if trains_stats['distance'] else 'N/A'}")
    print(f"  Class availability (counts where set): {trains_stats['class_fields']}")

    print("\n--- STATIONS ---")
    print(f"  Total records: {stations_stats['total_records']}")
    print(f"  Unique station codes: {len(set(stations_stats['station_codes']))}")
    print(f"  Duplicate station codes: {len(stations_stats['duplicate_station_codes'])}")
    if stations_stats['duplicate_station_codes']:
        print(f"  Examples: {stations_stats['duplicate_station_codes'][:10]}")
    print(f"  Missing geometry: {stations_stats['missing_geometry']}")
    print(f"  Missing 'code' field: {stations_stats['missing_fields'].get('stations.code', 0)}")
    print(f"  Missing 'name' field: {stations_stats['missing_fields'].get('stations.name', 0)}")
    print(f"  Missing 'state' field: {stations_stats['missing_fields'].get('stations.state', 0)}")
    print(f"  Missing 'zone' field: {stations_stats['missing_fields'].get('stations.zone', 0)}")
    print(f"  States: {Counter(stations_stats['states'])}")

    print("\n--- SCHEDULES ---")
    print(f"  Total records: {schedules_stats['total_records']}")
    print(f"  Missing 'train_number' field: {schedules_stats['missing_train_number']}")
    print(f"  Missing 'station_code' field: {schedules_stats['missing_station_code']}")
    print(f"  Missing 'day' field: {schedules_stats['missing_day']}")
    print(f"  Invalid journey days (not 1-7): {schedules_stats['invalid_day']}")
    print(f"  Missing 'arrival' time: {schedules_stats['missing_arrival']}")
    print(f"  Missing 'departure' time: {schedules_stats['missing_departure']}")
    print(f"  Sample arrival times: {schedules_stats['arrival_times'][:5]}")
    print(f"  Sample departure times: {schedules_stats['departure_times'][:5]}")
    print(f"  Duplicate schedule entries: {len(schedules_stats['duplicate_entries'])}")
    if schedules_stats['duplicate_entries']:
        print(f"  Examples: {schedules_stats['duplicate_entries'][:10]}")

    # === CROSS-VALIDATION ===
    print("\n" + "=" * 70)
    print("CROSS-VALIDATION CHECKS")
    print("=" * 70)

    # Validate train numbers in schedules exist in trains
    train_nums_trains = set(trains_stats['train_numbers'])
    train_nums_schedules = set(schedules_stats['train_numbers'])
    orphan_schedules = train_nums_schedules - train_nums_trains
    print(f"  Schedule train numbers not in trains.json: {len(orphan_schedules)}")
    if orphan_schedules:
        print(f"  Examples: {list(orphan_schedules)[:10]}")

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY & RECOMMENDATIONS")
    print("=" * 70)
    print(f"  Total train records: {trains_stats['total_records']}")
    print(f"  Total station records: {stations_stats['total_records']}")
    print(f"  Total schedule records: {schedules_stats['total_records']}")
    print(f"  Duplicate train numbers: {len(trains_stats['duplicate_train_numbers'])}")
    print(f"  Duplicate station codes: {len(stations_stats['duplicate_station_codes'])}")
    print(f"  Invalid journey days: {schedules_stats['invalid_day']}")
    print(f"  Missing arrival times: {schedules_stats['missing_arrival']}")
    print(f"  Missing departure times: {schedules_stats['missing_departure']}")
    print(f"  Orphan schedule train numbers: {len(orphan_schedules)}")
    print(f"  Records requiring investigation: see detailed report above")

    # Recommendation for development dataset size
    print("\n--- RECOMMENDATION FOR DEVELOPMENT ---")
    print(f"  Full dataset has {trains_stats['total_records']} trains.")
    print(f"  For development, use a subset of ~50-100 trains with complete schedules.")
    print(f"  This allows testing all features without overwhelming data volume.")
    print(f"  Select trains that cover diverse routes, train types, and station combinations.")

    # Save detailed report to file
    report = {
        "trains": trains_stats,
        "stations": stations_stats,
        "schedules": schedules_stats,
    }
    report_path = Path(__file__).parent.parent / "docs" / "data_quality_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\n  Detailed report saved to: {report_path}")

    print("\n" + "=" * 70)
    print("INSPECTION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()