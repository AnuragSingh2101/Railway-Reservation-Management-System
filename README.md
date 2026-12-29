# Railway Reservation Management System

A complete, academic railway ticket booking and reservation system built with Python, FastAPI, SQLite, and vanilla JavaScript. Designed for placement interviews and software engineering demonstrations.

## Project Overview

The Railway Reservation Management System is a simulated railway ticket booking platform where users can search trains, check seat availability, book tickets, generate PNR numbers, and manage their bookings. Administrators can manage trains, stations, and view all reservations.

**IMPORTANT**: This is an academic simulation project. It does NOT provide real-time Indian Railways seat availability or actual ticket bookings. All seat inventory is simulated internally for demonstration purposes.

## Problem Statement

Build a railway reservation system that allows:
- Users to register, login, search trains, book tickets, and manage bookings
- Administrators to manage trains, stations, and view all reservations
- Simulated seat availability tracking per train, date, and class
- PNR-based booking enquiry and cancellation

## Features

### User Features
- User registration and login with JWT authentication
- Search trains between two stations (using station codes)
- View train details and intermediate station schedules
- Check simulated seat availability by date and class
- Book railway tickets with passenger details
- Generate unique PNR numbers
- Retrieve booking details using PNR
- View booking history
- Cancel bookings (restores seat inventory)

### Admin Features
- Admin login through admin account
- Add, edit, and delete trains
- Add and update stations
- View all reservations
- Search bookings using PNR

### Technical Features
- SQLite database with SQLAlchemy ORM
- JWT-based authentication with role-based access control
- Database transactions for booking operations
- RESTful API with FastAPI auto-generated Swagger docs
- Vanilla JavaScript frontend with Fetch API
- Comprehensive data validation and cleaning scripts

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, Vanilla JavaScript, Fetch API |
| Backend | Python, FastAPI |
| Database | SQLite with SQLAlchemy ORM |
| Authentication | JWT (PyJWT), bcrypt password hashing |
| Validation | Pydantic |
| Testing | Pytest, FastAPI TestClient |
| Data Processing | Python (json, re, collections) |

## Architecture

The application follows a modular monolith architecture:

```
backend/
├── app/
│   ├── main.py              # FastAPI application entry point
│   ├── database.py          # SQLAlchemy database configuration
│   ├── models/              # SQLAlchemy database models
│   ├── schemas/             # Pydantic request/response schemas
│   ├── routers/             # FastAPI route handlers
│   ├── services/            # Business logic layer
│   └── core/                # Configuration, security, dependencies
└── requirements.txt

frontend/
├── index.html               # Home page
├── pages/                   # HTML pages
├── css/                     # Stylesheets
└── js/                      # JavaScript files

data/
├── raw/                     # Original Kaggle dataset (preserved)
└── processed/               # Cleaned dataset

scripts/
├── inspect_data.py          # Dataset inspection
├── validate_data.py         # Dataset validation
├── clean_data.py            # Dataset cleaning
└── import_data.py           # Database import

backend/tests/               # Pytest test suite
docs/                        # Documentation
```

### Database Schema

- **users**: User accounts (id, name, email, password_hash, role, created_at)
- **stations**: Railway stations (id, station_code, station_name, state, zone, coordinates)
- **trains**: Train information (id, train_number, train_name, source, destination, distance, type)
- **train_routes**: Intermediate stations for each train (id, train_id, station_id, stop_number, times, days)
- **bookings**: Ticket bookings (id, pnr, user_id, train_id, journey_date, class, status, fare)
- **passengers**: Passenger details (id, booking_id, name, age, gender, seat_number)
- **seat_inventory**: Seat availability (id, train_id, journey_date, class, total_seats, available_seats)

## Dataset

The system uses a Kaggle railway dataset containing:
- **trains.json**: 5,208 train records with numbers, names, routes, types
- **stations.json**: 8,990 station records with codes, names, locations
- **schedules.json**: 417,080 schedule records with times and journey days

**Data Limitations**: Schedules originate from a static Kaggle dataset and may be outdated. Seat inventory is simulated and does not reflect real railway capacities.

## Setup Instructions

Run these commands in PowerShell at the project root using Python 3.12.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m pip check
$env:APP_ENV = "development"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
~~~

Open [the application](http://127.0.0.1:8000/ui/) and [interactive API documentation](http://127.0.0.1:8000/docs). Use a single worker for the local simulation. A development key generated on startup expires with the process. For persistent sessions use APP_ENV=production and set a private SECRET_KEY in the environment or the root .env. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Restarting with a different key invalidates previously issued tokens.

The default database is backend/railway.db. Back up existing files before switching datasets. For **an empty database only**, run these commands from the root before starting the server. Cleaning replaces derived JSON files. Keep a copy of any local edits to those files.

~~~powershell
python scripts/clean_data.py
python scripts/import_data.py
~~~

Re-run cleaning before importing the bundled processed files. Two rows in the older schedule refer to a rejected station. The importer refuses an existing catalogue. For an isolated rebuild set DATABASE_URL to a fresh absolute SQLite URL, for example `sqlite:///C:/temp/railway-review.db`. Importing and serving must use the same database setting.

### Admin Access

Public registration assigns the user role. A trusted database operator can promote a verified account by updating its role to admin in the users table. Sign in again to refresh the navigation. Never grant privileges based on a browser-side role.

## API Endpoints

### Authentication
- `POST /api/auth/register` - User registration
- `POST /api/auth/login` - User login (returns a bearer token and user profile)

### Stations
- `GET /api/stations` - List all stations
- `GET /api/stations/{station_code}` - Get station by code

### Trains
- `GET /api/trains` - List all trains
- `GET /api/trains/search?source=XXX&destination=YYY` - Search trains
- `GET /api/trains/{train_id}` - Get train details
- `GET /api/trains/{train_id}/schedule` - Get train schedule

### Bookings
- `POST /api/bookings` - Create a booking
- `GET /api/bookings/my` - Get user's bookings
- `GET /api/bookings/pnr/{pnr}` - PNR enquiry
- `POST /api/bookings/{booking_id}/cancel` - Cancel booking
- `GET /api/availability` (public) or `GET /api/bookings/availability` (authenticated)

### Admin
- `POST /api/admin/trains` - Add train
- `PUT /api/admin/trains/{train_id}` - Update train
- `DELETE /api/admin/trains/{train_id}` - Delete train
- `POST /api/admin/stations` - Add station
- `GET /api/admin/bookings` - View all bookings

## Testing

From the project root run `python -m pytest backend/tests -q -W error`. Tests use temporary SQLite databases with foreign keys enabled. See the [resolution checklist](docs/resolution.md) for scope, results, and remaining limitations.

## Simulated Seat Inventory

Seat availability is simulated internally with these demonstration capacities:
- Sleeper: 100 seats
- 3AC: 60 seats
- 2AC: 40 seats
- 1AC: 20 seats
- Chair Car: 80 seats

These values are NOT official railway capacities.

See [verification and limitations](docs/resolution.md) for data counts, concurrency checks, browser coverage and the full issue checklist.

## Known Limitations

1. Seat inventory is simulated, not real-time
2. No payment gateway integration
3. No email notifications
4. Dataset is static and may be outdated
5. Single-server deployment (no microservices)

## Documentation

- [Issue checklist and verification](docs/resolution.md)

- API Documentation (Swagger): `http://localhost:8000/docs`
- Data Quality Report: `docs/data_quality_report.json`
- Validation Report: `docs/validation_report.json`

## Fresh Clone & Re-Setup Guide

When cloning this repository on a new machine (or after deleting the local folder), follow these steps:

```powershell
# 1. Clone the repository
git clone https://github.com/AnuragSingh2101/Railway-Reservation-Management-System.git
cd Railway-Reservation-Management-System

# 2. Create and activate a virtual environment, then install dependencies
python -m venv venv
.\venv\Scripts\activate
pip install -r backend/requirements.txt

# 3. Create backend/.env (do NOT commit this file)
# Generate a random SECRET_KEY:
python -c "import secrets; print('APP_ENV=development\nSECRET_KEY=' + secrets.token_urlsafe(48))" > backend\.env

# 4. Rebuild the local SQLite database (backend/railway.db) from data/raw/extracted/
python scripts/clean_data.py
python scripts/import_data.py

# 5. Run backend + frontend together in one command
.\venv\Scripts\python.exe -m uvicorn --app-dir backend app.main:app --reload --host 127.0.0.1 --port 8000
```

Open:
- **Frontend UI:** `http://127.0.0.1:8000/ui/`
- **API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health`

### What Is Excluded from Git (On Purpose)
- `backend/.env` — local `SECRET_KEY` (recreate with step 3 above).
- `backend/railway.db` — local SQLite database (rebuild with step 4 above; back it up separately only if you want to keep test users/bookings).
- `venv/` & `.review-env/` — Python virtual environments (recreate with step 2 above).
- `archive.zip` — raw zip archive (the extracted JSON files are already in `data/raw/extracted/`).

### What NOT to Do
- **Do not** commit `backend/.env`, `SECRET_KEY`, or `backend/railway.db`.
- **Do not** run with `APP_ENV=production` without setting a strong, random `SECRET_KEY` (≥ 32 chars) in the runtime environment.
- **Do not** point `DATABASE_URL` to a relative path like `sqlite:///./railway.db` if you start `uvicorn` from different directories — leave it commented out so `backend/railway.db` is always used.

## License

This is an academic project for placement interview demonstration purposes.