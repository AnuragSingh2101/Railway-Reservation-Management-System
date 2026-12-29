# Known Issues (Seat Availability, Concurrency & Data Consistency)

> Historical snapshot. See the [current checklist and test results](resolution.md) for the reviewed implementation.

This file tracks known behavioral/design issues documented without redesigning the booking engine yet.

## 1. Non-Atomic Seat Check and Decrement (Race Condition)
- **Severity:** High
- **Affected file:** `backend/app/services/booking_service.py`
- **Description:** `create_booking()` reads `available_seats` in `check_seat_availability()`, creates the booking/passengers, and later decrements `inventory.available_seats -= booking_data.total_passengers`. Under concurrent requests, two users can both pass the check and overbook the train.
- **Reproduction:** Send two simultaneous `POST /api/bookings` requests when `available_seats == 1`.
- **Recommended fix:** Use an atomic conditional SQL update (`UPDATE seat_inventory SET available_seats = available_seats - :n WHERE ... AND available_seats >= :n`) and verify `rowcount == 1` inside a transaction.

## 2. Duplicate Seat Numbers Across Bookings
- **Severity:** Medium
- **Affected file:** `backend/app/services/booking_service.py`
- **Description:** Seat numbers are assigned as `f"{booking_data.travel_class[:2]}-{1000 + i}"` where `i` starts at `0` for every booking, so different bookings on the same train/date/class receive identical seat numbers (`SL-1000`, `SL-1001`, ...).
- **Reproduction:** Create two separate bookings for the same train, date, and class.
- **Recommended fix:** Base seat numbers on current booked count or a sequence derived from `total_seats - available_seats`.

## 3. `created_at` Type Mismatch in `BookingResponse`
- **Severity:** Low
- **Affected file:** `backend/app/schemas/booking.py`
- **Description:** `BookingResponse.created_at` is typed as `Optional[str]` while the SQLAlchemy model column is `DateTime`. Pydantic v2 may reject converting a `datetime` object to `str`.
- **Reproduction:** Serialize a `Booking` ORM object through `BookingResponse`.
- **Recommended fix:** Change `created_at: Optional[datetime] = None` in `BookingResponse`.

## 4. Static Dataset Limitations
- **Severity:** Info
- **Affected files:** `data/raw/*.json`, `data/processed/*.json`, `docs/validation_report.json`
- **Description:** Source data is a static Kaggle snapshot with 22,561 missing journey days, 35 invalid journey days, 32,973 invalid time format entries (including `"None"`), and 928 duplicate schedule entries. It is not official or real-time Indian Railways data.
- **Recommended fix:** Keep the academic simulation disclaimer visible in the UI and README.
