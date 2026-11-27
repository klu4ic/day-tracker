from datetime import date, timedelta

TODAY = date.today().isoformat()


def test_default_tasks_seeded(auth):
    tasks = auth.get("/api/tasks").json()
    assert [t["key"] for t in tasks] == ["new", "anal", "order", "add", "dev", "call1", "call2"]
    dev = next(t for t in tasks if t["key"] == "dev")
    assert dev["kind"] == "timer" and dev["optional"] and dev["target"] == 3600


def test_set_and_read_entries(auth):
    assert auth.put(f"/api/days/{TODAY}/new", json={"value": 2}).status_code == 200
    assert auth.put(f"/api/days/{TODAY}/dev", json={"value": 1800}).status_code == 200
    # upsert, not duplicate
    assert auth.put(f"/api/days/{TODAY}/new", json={"value": 1}).json()["value"] == 1

    days = auth.get("/api/days").json()
    assert days[TODAY] == {"new": 1, "dev": 1800}


def test_zero_values_are_not_returned(auth):
    auth.put(f"/api/days/{TODAY}/call1", json={"value": 1})
    auth.put(f"/api/days/{TODAY}/call1", json={"value": 0})
    assert TODAY not in auth.get("/api/days").json()


def test_validation(auth):
    future = (date.today() + timedelta(days=5)).isoformat()
    assert auth.put(f"/api/days/{future}/new", json={"value": 1}).status_code == 422
    assert auth.put(f"/api/days/{TODAY}/new", json={"value": -1}).status_code == 422
    assert auth.put(f"/api/days/{TODAY}/unknown", json={"value": 1}).status_code == 404
    assert auth.put("/api/days/not-a-date/new", json={"value": 1}).status_code == 422


def test_reset_day(auth):
    auth.put(f"/api/days/{TODAY}/new", json={"value": 2})
    assert auth.delete(f"/api/days/{TODAY}").status_code == 204
    assert auth.get("/api/days").json() == {}


def test_import_never_overwrites(auth):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    auth.put(f"/api/days/{yesterday}/new", json={"value": 2})
    r = auth.post(
        "/api/days/import",
        json={"days": {yesterday: {"new": 1, "anal": 2, "bogus": 5}, TODAY: {"call1": 1}}},
    )
    assert r.json() == {"imported": 2}
    days = auth.get("/api/days").json()
    assert days[yesterday] == {"new": 2, "anal": 2}
    assert days[TODAY] == {"call1": 1}


def test_users_are_isolated(auth, client):
    from app.db import SessionLocal
    from app.services import create_user

    auth.put(f"/api/days/{TODAY}/new", json={"value": 2})
    with SessionLocal() as db:
        create_user(db, "other", "another-pass-1")
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"username": "other", "password": "another-pass-1"})
    assert client.get("/api/days").json() == {}
