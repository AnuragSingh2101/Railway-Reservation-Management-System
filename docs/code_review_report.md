# Code Review Report

> Historical snapshot. See the [current checklist and test results](resolution.md) for the reviewed implementation.

Scope: Static review of `backend/app/` (routers, services, models, schemas, security/dependencies), `backend/requirements.txt`, `backend/tests/`, and `frontend/`.

## What Works Well (By Design)
- Clean separation of concerns: `routers/` → `services/` → `models/`, with Pydantic schemas in `schemas/`.
- Password hashing uses `bcrypt` via `passlib`.
- JWT Bearer authentication and role-based `get_current_admin_user` dependency are in place.
- PNR enquiry (`GET /api/bookings/pnr/{pnr}`) filters by `user_id` so users cannot read other users' bookings.
- Cancellation checks ownership (`Booking.user_id == user_id`) and prevents cancelling an already `CANCELLED` booking.
- Train deletion checks for existing bookings before deleting.
- Test suite uses an isolated temporary SQLite database instead of `backend/railway.db`.

## Issues Found

### 1. Public Registration Allows Admin Privilege Escalation
- **Severity:** Critical
- **Affected files:** `backend/app/schemas/user.py`, `backend/app/services/auth_service.py`
- **Description:** `UserCreate` inherits `role: Optional[str] = "user"` from `UserBase`, and `register_user()` assigns `role=user_data.role or "user"`. Any caller can register an `admin` account via the public endpoint.
- **Reproduction:** `POST /api/auth/register` with `{"name": "Attacker", "email": "a@b.com", "password": "password123", "role": "admin"}`.
- **Recommended fix:** Remove `role` from `UserCreate` (keep it only on `UserResponse`) and hardcode `role="user"` inside `register_user()`.

### 2. Missing `status` Import in `booking_service.py`
- **Severity:** High
- **Affected file:** `backend/app/services/booking_service.py`
- **Description:** `create_booking()` (line 101) and `cancel_booking()` (line 199) reference `status.HTTP_400_BAD_REQUEST`, but `status` is never imported from `fastapi`. This triggers a `NameError` at runtime when seats are insufficient or when cancelling twice.
- **Reproduction:** Attempt to book more seats than available, or cancel a booking twice.
- **Recommended fix:** Change `from fastapi import HTTPException` to `from fastapi import HTTPException, status`.

### 3. First Booking Fails When Seat Inventory Row Does Not Yet Exist
- **Severity:** High
- **Affected file:** `backend/app/services/booking_service.py`
- **Description:** `check_seat_availability()` returns `False` if no `SeatInventory` row exists for `(train_id, journey_date, travel_class)`, so the first booking attempt on a new date/class always fails with insufficient seats.
- **Reproduction:** Call `POST /api/bookings` for a valid train/date/class before calling `/api/availability`.
- **Recommended fix:** Use `get_or_create_seat_inventory()` inside `create_booking()` before checking `available_seats >= total_passengers`.

### 4. Frontend & Test Payload Mismatch with `BookingCreate`
- **Severity:** High
- **Affected files:** `frontend/pages/booking.html`, `backend/tests/test_trains_and_bookings.py`, `backend/app/schemas/booking.py`
- **Description:** `BookingCreate` requires `source_station_id`, `destination_station_id`, `total_passengers`, `gender` (`Male`/`Female`/`Other`), and `travel_class` (`Sleeper`/`3AC`/`2AC`/`1AC`/`Chair Car`). Both `frontend/pages/booking.html` and `test_trains_and_bookings.py` send station codes, short class codes (`SL`, `3A`, ...), single-letter genders (`M`/`F`/`O`), and omit `total_passengers`.
- **Reproduction:** Submit the booking form in `frontend/pages/booking.html` or run `pytest backend/tests/test_trains_and_bookings.py`.
- **Recommended fix:** Align frontend form/JS and tests with the `BookingCreate` schema (or update schema/service to resolve station codes if desired after approval).

### 5. Missing `email-validator` Dependency
- **Severity:** Medium
- **Affected file:** `backend/requirements.txt`
- **Description:** `UserBase.email` and `UserLogin.email` use `pydantic.EmailStr`, which requires `email-validator`.
- **Reproduction:** Start FastAPI in a fresh venv built from `backend/requirements.txt`.
- **Recommended fix:** Add `email-validator` (or `pydantic[email]==2.5.3`) to `backend/requirements.txt`.

### 6. Hardcoded Fallback JWT Secret
- **Severity:** Medium
- **Affected file:** `backend/app/core/security.py`
- **Description:** `SECRET_KEY` defaults to `"your-secret-key-change-in-production"` if the env var is unset.
- **Reproduction:** Start the server without `SECRET_KEY` set in environment.
- **Recommended fix:** Require `SECRET_KEY` from `.env` outside development/testing.

### 7. Frontend Login Does Not Receive User Role
- **Severity:** Medium
- **Affected files:** `backend/app/services/auth_service.py`, `frontend/pages/login.html`
- **Description:** `create_login_token()` returns `{"access_token": ..., "token_type": "bearer"}` without a `user` object, so `login.html` never learns the user's `role` and the navbar never shows the Admin link.
- **Reproduction:** Log in as an admin user in `frontend/pages/login.html`.
- **Recommended fix:** Include minimal user metadata (`name`, `email`, `role`) in the login response or add a `GET /api/auth/me` endpoint.

### 8. N+1 Query in Train Search
- **Severity:** Medium
- **Affected file:** `backend/app/services/train_service.py`
- **Description:** `search_trains()` fetches all active trains and runs a separate `TrainRoute` query inside a Python loop for every train.
- **Reproduction:** Call `GET /api/trains/search` against the full 5,208-train dataset.
- **Recommended fix:** Replace with a single SQL self-join on `train_routes` where `source.stop_number < dest.stop_number`.
