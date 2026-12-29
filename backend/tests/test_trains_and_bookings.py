from datetime import date, timedelta

from sqlalchemy import event

JOURNEY = (date.today() + timedelta(days=2)).isoformat()

def _register_and_login(client, name, email, password="password123"):
    client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_train_search_and_route_ordering(db_and_client):
    _, client, train = db_and_client

    # Forward direction works
    ok = client.get("/api/trains/search?source=NDLS&destination=MMCT")
    assert ok.status_code == 200
    assert ok.json()["count"] == 1
    assert ok.json()["trains"][0]["train_number"] == "12952"

    # Intermediate stop works
    mid = client.get("/api/trains/search?source=NDLS&destination=KOTA")
    assert mid.status_code == 200
    assert mid.json()["count"] == 1

    # Reverse direction must NOT match
    rev = client.get("/api/trains/search?source=MMCT&destination=NDLS")
    assert client.get("/api/trains/search?source=aa&destination=AA").status_code == 400
    assert rev.status_code == 200
    assert rev.json().get("trains", []) == []

    # Schedule retrieval
    sched = client.get(f"/api/trains/{train.id}/schedule")
    assert sched.status_code == 200
    assert len(sched.json()["route"]) == 3


def test_booking_cancellation_and_seat_restoration(db_and_client):
    _, client, train = db_and_client
    headers = _register_and_login(client, "User1", "u1@example.com")
    other_headers = _register_and_login(client, "User2", "u2@example.com")

    avail_before = client.get(
        f"/api/availability?train_id={train.id}&journey_date={JOURNEY}&travel_class=Sleeper"
    )
    assert avail_before.status_code == 200
    before_seats = avail_before.json()["available_seats"]

    src_id = client.get("/api/stations/NDLS").json()["id"]
    dst_id = client.get("/api/stations/MMCT").json()["id"]

    # Book 2 passengers
    booking_res = client.post(
        "/api/bookings",
        headers=headers,
        json={
            "train_id": train.id,
            "source_station_id": src_id,
            "destination_station_id": dst_id,
            "journey_date": JOURNEY,
            "travel_class": "Sleeper",
            "total_passengers": 2,
            "passengers": [
                {"passenger_name": "P1", "age": 28, "gender": "Male"},
                {"passenger_name": "P2", "age": 26, "gender": "Female"},
            ],
        },
    )
    assert booking_res.status_code == 201
    booking = booking_res.json()
    assert booking["booking_status"] == "CONFIRMED"
    assert booking["total_fare"] == 400
    assert isinstance(booking["created_at"], str)
    assert booking["total_passengers"] == 2
    pnr = booking["pnr"]
    booking_id = booking["id"]

    # Seats decremented
    avail_after = client.get(
        f"/api/availability?train_id={train.id}&journey_date={JOURNEY}&travel_class=Sleeper"
    )
    assert avail_after.json()["available_seats"] == before_seats - 2

    # Owner can view by PNR
    pnr_ok = client.get(f"/api/bookings/pnr/{pnr}", headers=headers)
    assert pnr_ok.status_code == 200

    # Other user cannot view owner's PNR
    pnr_denied = client.get(f"/api/bookings/pnr/{pnr}", headers=other_headers)
    assert pnr_denied.status_code in (403, 404)

    denied = client.post(f"/api/bookings/{booking_id}/cancel", headers=other_headers)
    assert denied.status_code == 404
    assert client.get("/api/bookings/my", headers=other_headers).json() == []
    assert client.get("/api/bookings/my", headers=headers).json()[0]["booking_status"] == "CONFIRMED"

    # Cancel restores seats
    cancel_ok = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["booking_status"] == "CANCELLED"

    avail_restored = client.get(
        f"/api/availability?train_id={train.id}&journey_date={JOURNEY}&travel_class=Sleeper"
    )
    assert avail_restored.json()["available_seats"] == before_seats

    # Repeated cancellation rejected
    cancel_again = client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert cancel_again.status_code in (400, 404)


def test_admin_authorization_rejected_for_regular_user(db_and_client):
    _, client, _ = db_and_client
    headers = _register_and_login(client, "Regular", "reg@example.com")

    res = client.get("/api/admin/bookings", headers=headers)
    assert res.status_code == 403


def test_reuse_cancelled_seat_and_validate_route(db_and_client):
    db, client, train = db_and_client
    headers = _register_and_login(client, "Test", "seats@example.com")
    src = client.get("/api/stations/NDLS").json()["id"]
    dst = client.get("/api/stations/MMCT").json()["id"]
    payload = dict(train_id=train.id, source_station_id=src, destination_station_id=dst,
                   journey_date=JOURNEY, travel_class="Sleeper", total_passengers=1,
                   passengers=[dict(passenger_name="Passenger", age=23, gender="Male")])

    def book(**changes):
        return client.post("/api/bookings", headers=headers, json={**payload, **changes})

    assert book(source_station_id=dst, destination_station_id=src).status_code == 400
    assert book(journey_date="2000-01-01").status_code == 422
    assert book(journey_date="2030-02-30").status_code == 422
    assert book(total_passengers=2).status_code == 400
    assert book(travel_class="unknown").status_code == 400
    assert book(train_id=999).status_code == 404
    assert book(source_station_id=src, destination_station_id=src).status_code == 400
    assert book(passengers=[dict(passenger_name="   ", age=30, gender="Male")]).status_code == 422
    first = book().json()
    second = book().json()
    assert client.post(f"/api/bookings/{first['id']}/cancel", headers=headers).status_code == 200
    third = book().json()
    assert first["passengers"][0]["seat_number"] == third["passengers"][0]["seat_number"]
    assert second["passengers"][0]["seat_number"] != third["passengers"][0]["seat_number"]


def test_concurrent_inventory_and_cancel(db_and_client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.core.config import SEAT_CAPACITIES
    from app.models.seat_inventory import SeatInventory

    db, client, train = db_and_client
    headers = _register_and_login(client, "Race", "race@example.com")
    monkeypatch.setitem(SEAT_CAPACITIES, "Sleeper", 1)
    body = dict(train_id=train.id, journey_date=JOURNEY, travel_class="Sleeper",
                source_station_id=client.get("/api/stations/NDLS").json()["id"],
                destination_station_id=client.get("/api/stations/MMCT").json()["id"],
                total_passengers=1, passengers=[dict(passenger_name="A", age=21, gender="Other")])
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: client.post("/api/bookings", json=body, headers=headers), range(2)))
        assert sorted(r.status_code for r in results) == [201, 201]
        statuses = sorted(r.json()["booking_status"] for r in results)
        assert statuses == ["CONFIRMED", "RAC"]
        confirmed = next(r.json() for r in results if r.json()["booking_status"] == "CONFIRMED")
        rac = next(r.json() for r in results if r.json()["booking_status"] == "RAC")
        url = f"/api/bookings/{confirmed['id']}/cancel"
        cancellations = list(pool.map(lambda _: client.post(url, headers=headers), range(2)))
        assert sorted(r.status_code for r in cancellations) == [200, 400]
    # RAC booking should have been auto-promoted to CONFIRMED, occupying the freed seat.
    promoted = client.get(f"/api/bookings/pnr/{rac['pnr']}", headers=headers).json()
    assert promoted["booking_status"] == "CONFIRMED"
    assert db.query(SeatInventory).one().available_seats == 0


def test_public_availability_is_read_only(db_and_client):
    from app.models.seat_inventory import SeatInventory
    db, client, train = db_and_client
    params = dict(train_id=train.id, journey_date=JOURNEY, travel_class="Sleeper")
    assert client.get("/api/availability", params=params).json()["available_seats"] == 100
    assert client.get("/api/bookings/availability", params=params).status_code in (401, 403)
    headers = _register_and_login(client, "Availability", "availability@example.com")
    private = client.get("/api/bookings/availability", headers=headers, params=params)
    assert private.status_code == 200
    assert private.json() == client.get("/api/availability", params=params).json()
    assert client.get("/api/availability", params={**params, "train_id": 999}).status_code == 404
    assert client.get("/api/availability", params={**params, "travel_class": "bad"}).status_code == 400
    assert db.query(SeatInventory).count() == 0


def test_admin_train_lifecycle(db_and_client):
    from app.models.user import User
    db, client, _ = db_and_client
    headers = _register_and_login(client, "Operator", "operator@example.com")
    user = db.query(User).filter_by(email="operator@example.com").one()
    user.role = "admin"
    db.commit()
    body = dict(train_number="90129", train_name="Direct", from_station_code="NDLS", to_station_code="KOTA")
    created = client.post("/api/admin/trains", json=body, headers=headers)
    assert created.status_code == 201, created.text
    key = created.json()["id"]
    path = f"/api/admin/trains/{key}"
    assert client.put(path, json={"to_station_code": "MMCT"}, headers=headers).status_code == 200
    schedule = client.get(f"/api/trains/{key}/schedule").json()["route"]
    assert [s["station_code"] for s in schedule] == ["NDLS", "MMCT"]
    assert client.delete(path, headers=headers).status_code == 200
    assert client.get(f"/api/trains/{key}").status_code == 404
    assert client.get("/api/admin/stations?limit=-1", headers=headers).status_code == 422
    assert client.get("/api/admin/stations?limit=1&skip=1", headers=headers).json()[0]["id"] == 2
    path = "/api/admin/stations"
    station = client.get(path + "?limit=1", headers=headers).json()[0]["station_code"]
    assert client.put(f"{path}/{station}", headers=headers, json={"is_active": False}).status_code == 200
    assert client.get(f"/api/stations/{station}").status_code == 404
    assert client.get(path + "?limit=1", headers=headers).json()[0]["is_active"] is False
    assert client.put(f"{path}/{station}", headers=headers, json={"is_active": True}).status_code == 200
    assert client.get(f"/api/stations/{station.lower()}").status_code == 200


def test_route_search_query_count(db_and_client):
    db, client, train = db_and_client
    statements = []

    def capture(connection, cursor, statement, parameters, context, many):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    # Add more than one match, so a per-train query cannot pass this check.
    from app.models.train import Train
    from app.models.train_route import TrainRoute

    stops = [(route.station_id, route.stop_number) for route in train.routes]
    for i in range(3):
        extra = Train(
            train_number=f"TEST-{i}", train_name=f"Service {i}",
            from_station_code=train.from_station_code, to_station_code=train.to_station_code,
        )
        extra.routes = [TrainRoute(station_id=station, stop_number=stop) for station, stop in stops]
        db.add(extra)
    db.commit()
    params = {"source": train.from_station_code, "destination": train.to_station_code}
    event.listen(db.get_bind(), "before_cursor_execute", capture)
    try:
        res = client.get("/api/trains/search", params=params)
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", capture)
    assert res.status_code == 200
    assert len(res.json()["trains"]) == 4
    assert len(statements) == 1
