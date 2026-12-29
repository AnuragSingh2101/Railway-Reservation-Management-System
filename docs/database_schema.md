# Database Schema

See [current verification and rollout notes](resolution.md) for the tested implementation. Booking inventory is keyed by train, journey date and class. Read-only requests use the default capacity until the first successful sale. Routes are indexed by station, train and stop order. Confirmed seat allocation uses the inventory key plus booking status.

The application uses **SQLite** with **SQLAlchemy 2.0** (`backend/railway.db`).

## Tables

1. **`users`**
   - `id` (PK), `name`, `email` (unique, indexed), `password_hash`, `role` (`user` / `admin`), `is_active`, `created_at`
2. **`stations`**
   - `id` (PK), `station_code` (unique, indexed), `station_name`, `state`, `zone`, `address`, `is_active`
3. **`trains`**
   - `id` (PK), `train_number` (unique, indexed), `train_name`, `train_type`, `from_station_code`, `from_station_name`, `to_station_code`, `to_station_name`, `zone`, `duration_h`, `duration_m`, `total_distance`, `is_active`
4. **`train_routes`**
   - `id` (PK), `train_id` (FK -> `trains.id`), `station_id` (FK -> `stations.id`), `stop_number`, `arrival_time`, `departure_time`, `arrival_day`, `departure_day`
   - Used to determine ordered intermediate stops so search requires `source.stop_number < dest.stop_number`.
5. **`bookings`**
   - `id` (PK), `pnr` (unique, indexed), `user_id` (FK -> `users.id`), `train_id` (FK -> `trains.id`), `source_station_id` (FK -> `stations.id`), `destination_station_id` (FK -> `stations.id`), `journey_date`, `travel_class`, `total_passengers`, `booking_status` (`CONFIRMED` / `CANCELLED`), `total_fare`, `created_at`
6. **`passengers`**
   - `id` (PK), `booking_id` (FK -> `bookings.id`), `passenger_name`, `age`, `gender`, `seat_number`
7. **`seat_inventory`**
   - `id` (PK), `train_id` (FK -> `trains.id`), `journey_date`, `travel_class`, `total_seats`, `available_seats`
   - Unique per `(train_id, journey_date, travel_class)`.

## Notes
- Train and station schedules come from a static Kaggle dataset.
- Seat inventory and fares are simulated internally for academic demonstration.
