# API Documentation

Interactive Swagger UI is available at `http://127.0.0.1:8000/docs` when the backend is running.

## Request conventions

Use the current schema examples in [OpenAPI](http://127.0.0.1:8000/docs). The single-origin interface is served at /ui/. Login returns access_token, token_type and the user profile. Send the access token in the Authorization header with the Bearer scheme. Public registration always creates a regular user. Only owners may look up a PNR or cancel their booking.

Select a future date or today in YYYY-MM-DD format. Use Sleeper, 3AC, 2AC, 1AC or Chair Car. The selected date identifies simulated inventory. Static schedules do not describe weekly operating days. A booking body requires positive train and station IDs, an ordered pair of active stops, travel_class, journey_date, total_passengers and a matching passengers array. Supply passenger_name, age and gender for each passenger. Limit a request to ten passengers. Availability reads have no side effects.

### Resolve a booking request

1. Get the station IDs with GET /api/stations/{station_code}. Choose an ordered pair from the train schedule.
2. Read GET /api/availability for the same train, future date and class. Its response is a snapshot. A booking transaction rechecks stock.
3. Submit POST /api/bookings with an owner bearer token. Replace the ID values below with values returned by your own database. Set journey_date to a valid future day.

~~~json
{
  "train_id": 1,
  "source_station_id": 2,
  "destination_station_id": 3,
  "journey_date": "2035-01-15",
  "travel_class": "Sleeper",
  "total_passengers": 1,
  "passengers": [
    {"passenger_name": "Example Traveller", "age": 31, "gender": "Other"}
  ]
}
~~~

A successful sale returns HTTP 201 and includes id, pnr, booking_status, total_fare, created_at and passengers with seat_number. Use the id for cancellation. Use the PNR string for enquiries to preserve leading zeroes. Use GET /api/bookings/my to check the outcome after a connection loss before submitting a second sale. Inventory is restored only once on cancellation.

## Endpoints

### Authentication (`/api/auth`)
- `POST /api/auth/register` — Register a new user.
- `POST /api/auth/login` — Authenticate and receive a JWT Bearer token.

### Stations (`/api/stations`)
- `GET /api/stations` — List stations.
- `GET /api/stations/{station_code}` — Get station details by code.

### Trains (`/api/trains`)
- `GET /api/trains` — List trains.
- `GET /api/trains/search?source=NDLS&destination=MMCT&journey_date=YYYY-MM-DD` — Search trains using ordered stops.
- `GET /api/trains/{train_id}` — Get train details.
- `GET /api/trains/{train_id}/schedule` — Get ordered intermediate schedule.

### Availability
- `GET /api/availability?train_id=1&journey_date=YYYY-MM-DD&travel_class=Sleeper` — Public simulated seat availability check.
- `GET /api/bookings/availability` — Authenticated alias for seat availability check.

### Bookings (`/api/bookings`, requires Bearer token)
- `POST /api/bookings` — Create a booking with passengers and decrement seat inventory.
- `GET /api/bookings/my` — List current user's bookings.
- `GET /api/bookings/pnr/{pnr}` — Retrieve booking details by PNR (owner only).
- `POST /api/bookings/{booking_id}/cancel` — Cancel a confirmed booking and restore seats.

### Admin (`/api/admin`, requires `admin` role)
- `GET /api/admin/trains`, `POST /api/admin/trains`, `PUT /api/admin/trains/{train_id}`, `DELETE /api/admin/trains/{train_id}`
- `GET /api/admin/stations`, `POST /api/admin/stations`, `PUT /api/admin/stations/{station_code}`
- `GET /api/admin/bookings` — View all bookings.
