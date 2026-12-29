# Data Quality Report

> This data profile describes the original snapshot. See [cleaning and import results](resolution.md) for the processed counts and the difference from the bundled SQLite catalogue.

Source: Static Kaggle railway dataset (`archive.zip` → `data/raw/trains.json`, `stations.json`, `schedules.json`).
Generated from [validation_report.json](file:///c:/Users/hp/OneDrive/Desktop/Railway%20Reservation%20Management%20System/docs/validation_report.json).

## Summary Statistics

| Metric | Count |
| --- | ---: |
| Total trains | 5,208 |
| Total stations | 8,990 |
| Total schedule rows | 417,080 |
| Valid station codes | 8,990 |
| Valid train numbers | 5,208 |

## Validation Checks

| Check | Count | Notes |
| --- | ---: | --- |
| Invalid train origin codes | 0 | All origins exist in `stations.json` |
| Invalid train destination codes | 0 | All destinations exist in `stations.json` |
| Orphan schedule train numbers | 0 | All schedules match a train |
| Orphan schedule station codes | 0 | All schedules match a station |
| Missing journey days | 22,561 | Blank/null day values |
| Invalid journey days | 35 | E.g., day 8–10 on trains `53017`, `41112` |
| Invalid time format entries | 32,973 | Includes `"None"` arrival/departure at terminal/origin stops |
| Duplicate schedule entries | 928 | Duplicate `(train, station, stop)` tuples |

## Disclaimer
Because this data comes from a static Kaggle dataset, schedules may be outdated and should not be treated as official or real-time Indian Railways data.
