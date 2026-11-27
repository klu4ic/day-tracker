"""Shared test fixtures: an isolated in-memory database and a signed-in API client."""
import datetime
from copy import deepcopy
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

OWNER = {'id': 'user-1', 'email': 'owner@example.com'}
OTHER = {'id': 'user-2', 'email': 'friend@example.com'}
TODAY = datetime.date(2026, 11, 27)
NOW = datetime.datetime(2026, 11, 27, 12, 0)


def memory_sessionmaker():
    from database import Base
    import models  # noqa: F401

    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)

    @event.listens_for(engine, 'connect')
    def _fk(dbapi_connection, _record):
        dbapi_connection.execute('PRAGMA foreign_keys=ON')

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False), engine


class SignedInClient:
    """TestClient for the real app with Supabase and the DB replaced."""

    def __init__(self, testcase, identity=OWNER, allowed_emails=(OWNER['email'],)):
        from fastapi.testclient import TestClient

        import app as app_module
        from config import DEFAULT, config
        from database import get_db

        self.Session, engine = memory_sessionmaker()
        testcase.addCleanup(engine.dispose)

        data = deepcopy(DEFAULT)
        data['supabase'] = {'url': 'https://test.supabase.co', 'anon_key': 'anon'}
        data['access_control']['emails'] = list(allowed_emails)
        for patcher in (
            patch.object(config, 'data', data),
            patch('auth.verify_token', side_effect=lambda token: dict(self.identity)),
        ):
            patcher.start()
            testcase.addCleanup(patcher.stop)

        def override_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        self.app = app_module.app
        self.app.dependency_overrides[get_db] = override_db
        testcase.addCleanup(self.app.dependency_overrides.clear)

        self.identity = identity
        self.client = TestClient(self.app)
        self.client.cookies.set('sb-access-token', 'token')

    def __getattr__(self, name):
        return getattr(self.client, name)
