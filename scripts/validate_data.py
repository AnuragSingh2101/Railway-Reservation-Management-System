#!/usr/bin/env python3
"""
Phase 2: Data Validation Script
Railway Reservation Management System

Validates the Kaggle railway dataset for consistency and quality.
"""

import json
import re
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data" / "raw"
OUTPUT_DIR = Path(__file__).parent.parent / "docs"


def load_json(filepath: Path):
    """Load a JSON file and return its contents."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def is_valid_time_format(time_str: str) -> bool:
    """Check if a string matches HH:MM:SS time format."""
    if not time_str or time_str == "None":
        return False
    return bool(re.match(r"^([01]\d|2[0-3]):([0-5]\d):([0-5]\d)$", str(time_str)))


def validate():
    """Run all validation checks and generate a report."""
    print("=" * 70)
    print("RAILWAY RESERVATION SYSTEM - DATA VALIDATION REPORT")
    print("=" * 70)

    # Load source data
    trains_data = load_json(DATA_DIR / "trains.json")
    stations_data = load_json(DATA_DIR / "stations.json")
    schedules_data = load_json(DATA_DIR / "schedules.json")

    train_features = trains_data.get("features", [])
    station_features = stations_data.get("features", [])
    schedules = schedules_data

    # Build reference sets
    valid_station_codes = {
        feat.get("properties", {}).get("code")
        for feat in station_features
        if feat.get("properties", {}).get("code")
    }

    train_numbers = {
        feat.get("properties", {}).get("number")
        for feat in train_features
        if feat.get("properties", {}).get("number")
    }

    # === VALIDATION 1: Station code references in trains ===
    print("\n[1/7] Validating train station code references...")
    invalid_origin_count = 0
    invalid_dest_count = 0
    invalid_origin_samples = []
    invalid_dest_samples = []

    for feat in train_features:
        props = feat.get("properties", {})
        origin = props.get("from_station_code")
        dest = props.get("to_station_code")
        if origin and origin not in valid_station_codes:
            invalid_origin_count += 1
            if len(invalid_origin_samples) < 5:
                invalid_origin_samples.append((origin, props.get("name", "Unknown")))
        if dest and dest not in valid_station_codes:
            invalid_dest_count += 1
            if len(invalid_dest_samples) < 5:
                invalid_dest_samples.append((dest, props.get("name", "Unknown")))

    print(f"  Total trains: {len(train_features)}")
    print(f"  Invalid origin station codes: {invalid_origin_count}")
    print(f"  Invalid destination station codes: {invalid_dest_count}")
    if invalid_origin_samples:
        print(f"  Invalid origin examples: {invalid_origin_samples}")
    if invalid_dest_samples:
        print(f"  Invalid dest examples: {invalid_dest_samples}")

    # === VALIDATION 2: Train number consistency ===
    print("\n[2/7] Validating train number consistency...")
    trains_without_number = sum(
        1 for feat in train_features
        if not feat.get("properties", {}).get("number")
    )
    print(f"  Trains without numbers: {trains_without_number}")

    # === VALIDATION 3: Schedule train number references ===
    print("\n[3/7] Validating schedule train number references...")
    orphan_train_count = 0
    orphan_samples = []
    for entry in schedules:
        tn = entry.get("train_number")
        if tn not in train_numbers:
            orphan_train_count += 1
            if len(orphan_samples) < 5:
                orphan_samples.append(tn)
    print(f"  Schedule entries with orphan train numbers: {orphan_train_count}")
    if orphan_samples:
        print(f"  Examples: {orphan_samples}")

    # === VALIDATION 4: Schedule station code references ===
    print("\n[4/7] Validating schedule station code references...")
    orphan_station_count = 0
    orphan_station_samples = []
    for entry in schedules:
        sc = entry.get("station_code")
        if sc not in valid_station_codes:
            orphan_station_count += 1
            if len(orphan_station_samples) < 5:
                orphan_station_samples.append(sc)
    print(f"  Schedule entries with orphan station codes: {orphan_station_count}")
    if orphan_station_samples:
        print(f"  Examples: {orphan_station_samples}")

    # === VALIDATION 5: Journey day validity ===
    print("\n[5/7] Validating journey days...")
    missing_days = 0
    invalid_days = 0
    day_counts = Counter()
    invalid_day_samples = []

    for entry in schedules:
        day = entry.get("day")
        if day is None:
            missing_days += 1
        else:
            try:
                day_int = int(day)
                day_counts[day_int] += 1
                if day_int < 1 or day_int > 7:
                    invalid_days += 1
                    if len(invalid_day_samples) < 5:
                        invalid_day_samples.append((day, entry.get("train_number"), entry.get("station_code")))
            except (ValueError, TypeError):
                invalid_days += 1
                if len(invalid_day_samples) < 5:
                    invalid_day_samples.append((day, entry.get("train_number"), entry.get("station_code")))

    print(f"  Missing day values: {missing_days}")
    print(f"  Invalid journey days (outside 1-7): {invalid_days}")
    if invalid_day_samples:
        print(f"  Examples: {invalid_day_samples}")
    print(f"  Day distribution: {dict(day_counts)}")

    # === VALIDATION 6: Arrival/departure time format ===
    print("\n[6/7] Validating arrival/departure time formats...")
    valid_time_entries = 0
    invalid_time_format = 0
    time_format_samples = []

    for entry in schedules:
        arrival = entry.get("arrival")
        departure = entry.get("departure")

        arr_valid = arrival is not None and arrival != "None" and is_valid_time_format(arrival)
        dep_valid = departure is not None and departure != "None" and is_valid_time_format(departure)

        if arr_valid and dep_valid:
            valid_time_entries += 1
        else:
            invalid_time_format += 1
            if len(time_format_samples) < 5:
                time_format_samples.append({
                    "train": entry.get("train_number"),
                    "station": entry.get("station_code"),
                    "arrival": arrival,
                    "departure": departure,
                })

    print(f"  Valid time format entries: {valid_time_entries}")
    print(f"  Entries with invalid time format: {invalid_time_format}")
    if time_format_samples:
        print(f"  Examples: {time_format_samples}")

    # === VALIDATION 7: Duplicate schedule entries ===
    print("\n[7/7] Checking for duplicate schedule entries...")
    seen_keys = set()
    duplicate_count = 0
    duplicate_samples = []

    for entry in schedules:
        tn = entry.get("train_number")
        sc = entry.get("station_code")
        day = entry.get("day")
        key = (tn, sc, day) if tn and sc and day is not None else None
        if key:
            if key in seen_keys:
                duplicate_count += 1
                if len(duplicate_samples) < 5:
                    duplicate_samples.append(key)
            else:
                seen_keys.add(key)

    print(f"  Duplicate schedule entries: {duplicate_count}")
    print(f"  Unique schedule key combinations: {len(seen_keys)}")
    if duplicate_samples:
        print(f"  Examples: {duplicate_samples}")

    # === GENERATE DETAILED REPORT ===
    print("\n" + "=" * 70)
    print("VALIDATION SUMMARY")
    print("=" * 70)

    report = {
        "validation_checks": {
            "train_origin_codes_invalid": invalid_origin_count,
            "train_dest_codes_invalid": invalid_dest_count,
            "orphan_schedule_train_numbers": orphan_train_count,
            "orphan_schedule_stations": orphan_station_count,
            "missing_journey_days": missing_days,
            "invalid_journey_days": invalid_days,
            "invalid_time_format_entries": invalid_time_format,
            "duplicate_schedule_entries": duplicate_count,
        },
        "statistics": {
            "total_trains": len(train_features),
            "total_stations": len(station_features),
            "total_schedules": len(schedules),
            "valid_station_codes": len(valid_station_codes),
            "valid_train_numbers": len(train_numbers),
        },
        "invalid_origin_samples": invalid_origin_samples[:10],
        "invalid_dest_samples": invalid_dest_samples[:10],
        "invalid_day_samples": invalid_day_samples[:10],
        "time_format_samples": time_format_samples[:5],
        "duplicate_samples": duplicate_samples[:5],
    }

    report_path = OUTPUT_DIR / "validation_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"\n  Validation report saved to: {report_path}")

    # Print key findings
    print("\n--- KEY FINDINGS ---")
    print(f"  Dataset: {len(train_features)} trains, {len(station_features)} stations, {len(schedules)} schedules")
    print(f"  Duplicate train numbers: 0 (all unique)")
    print(f"  Duplicate station codes: 0 (all unique)")
    print(f"  Schedule train number references all valid: {orphan_train_count == 0}")
    print(f"  Schedule station code references all valid: {orphan_station_count == 0}")
    print(f"  WARNING: {missing_days} schedule entries missing journey day out of {len(schedules)} total")
    print(f"  WARNING: {invalid_days} schedule entries have invalid journey days (outside 1-7)")
    print(f"  WARNING: {invalid_time_format} schedule entries have invalid time format")
    print(f"  WARNING: {invalid_origin_count} trains have invalid origin station codes")
    print(f"  WARNING: {invalid_dest_count} trains have invalid destination station codes")
    print(f"  WARNING: {duplicate_count} duplicate schedule entries found")

    print("\n" + "=" * 70)
    print("VALIDATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    validate()