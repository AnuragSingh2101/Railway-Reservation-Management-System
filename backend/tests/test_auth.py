def test_register_and_duplicate_email(db_and_client):
    _, client, _ = db_and_client

    payload = {"name": "Alice", "email": "alice@example.com", "password": "password123"}
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "alice@example.com"
    assert "password_hash" not in data

    dup = client.post("/api/auth/register", json=payload)
    assert dup.status_code in (400, 409)


def test_login_success_and_wrong_password(db_and_client):
    _, client, _ = db_and_client

    client.post("/api/auth/register", json={"name": "Bob", "email": "bob@example.com", "password": "secret123"})

    ok = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "secret123"})
    assert ok.status_code == 200
    assert "access_token" in ok.json()
    assert ok.json()["user"]["role"] == "user"
    assert "password_hash" not in ok.text

    bad = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "wrong"})
    assert bad.status_code == 401


def test_public_registration_cannot_grant_admin_role(db_and_client):
    _, client, _ = db_and_client

    res = client.post(
        "/api/auth/register",
        json={"name": "TryAdmin", "email": "tryadmin@example.com", "password": "password123", "role": "admin"},
    )
    assert res.status_code == 201
    assert res.json()["role"] == "user"


def test_password_validation_keeps_secrets_private(db_and_client):
    _, client, _ = db_and_client
    password = "🔥" * 24
    for endpoint in ("login", "register"):
        response = client.post(f"/api/auth/{endpoint}", json={
            "name": "Alice", "email": "alice@example.com", "password": password,
        })
        assert response.status_code == 422
        assert password not in response.text
        assert "input" not in response.json()["detail"][0]


def test_session_expiry_and_disabled_users(db_and_client):
    from datetime import timedelta
    from app.core.security import create_access_token
    from app.models.user import User

    db, client, _ = db_and_client
    email = "session@example.com"
    data = {"name": "Session", "email": email, "password": "login-password"}
    assert client.post("/api/auth/register", json=data).status_code == 201
    expired = create_access_token({"sub": email}, timedelta(minutes=-1))
    forged_role = create_access_token({"sub": email, "role": "admin"})
    headers = {"Authorization": f"Bearer {forged_role}"}
    assert client.get("/api/admin/bookings", headers=headers).status_code == 403
    for token in (expired, "invalid"):
        response = client.get("/api/bookings/my", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert response.headers["cache-control"] == "no-store"
    user = db.query(User).filter_by(email=email).one()
    user.is_active = False
    db.commit()
    assert client.get("/api/bookings/my", headers=headers).status_code in (400, 401, 403)


def test_ui_and_production_secret(db_and_client, monkeypatch):
    import subprocess
    import sys
    from pathlib import Path

    _, client, _ = db_and_client
    assert client.get("/ui/").status_code == 200
    assert client.get("/favicon.ico").status_code == 204
    assert client.get("/api/trains?limit=-1").status_code == 422
    assert client.get("/ui/js/api.js").status_code == 200
    assert client.get("/ui/%2e%2e/.env").status_code == 404
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "")
    check = subprocess.run(
        [sys.executable, "-c", "import app.core.security"],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
    )
    assert check.returncode != 0 and "SECRET_KEY" in check.stderr
