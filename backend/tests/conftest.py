import os
import tempfile

# Must be set before the app is imported: settings and the engine are created at import time.
_TMP = tempfile.mkdtemp(prefix="day-tracker-tests-")
os.environ["DT_DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["DT_COOKIE_SECURE"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import login_limiter  # noqa: E402
from app.services import create_user  # noqa: E402

PASSWORD = "secret-pass-123"


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    login_limiter.clear()
    yield


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, headers={"X-Requested-With": "day-tracker"})


@pytest.fixture
def user() -> str:
    with SessionLocal() as db:
        return create_user(db, "Evkei", PASSWORD).username


@pytest.fixture
def auth(client: TestClient, user: str) -> TestClient:
    r = client.post("/api/auth/login", json={"username": user, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return client
