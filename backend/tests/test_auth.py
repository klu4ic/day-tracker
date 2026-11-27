from fastapi.testclient import TestClient

from app.main import app

from .conftest import PASSWORD


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_protected_routes_need_login(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/days").status_code == 401


def test_login_me_logout(client, user):
    r = client.post("/api/auth/login", json={"username": "EVKEI ", "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["username"] == "evkei"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie

    assert client.get("/api/auth/me").json()["username"] == "evkei"
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_wrong_password(client, user):
    r = client.post("/api/auth/login", json={"username": user, "password": "nope-nope"})
    assert r.status_code == 401
    r = client.post("/api/auth/login", json={"username": "ghost", "password": "nope-nope"})
    assert r.status_code == 401


def test_login_rate_limit(client, user):
    for _ in range(10):
        client.post("/api/auth/login", json={"username": user, "password": "wrong-pass"})
    r = client.post("/api/auth/login", json={"username": user, "password": PASSWORD})
    assert r.status_code == 429


def test_writes_require_csrf_header(user):
    bare = TestClient(app)
    r = bare.post("/api/auth/login", json={"username": user, "password": PASSWORD})
    assert r.status_code == 403
