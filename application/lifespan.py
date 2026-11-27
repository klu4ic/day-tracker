"""Application startup and composition helpers."""
from contextlib import asynccontextmanager

from database import engine
from migrations.bootstrap import prepare_runtime_database


def create_application_lifespan():
    @asynccontextmanager
    async def lifespan(app):
        prepare_runtime_database(engine)
        yield

    return lifespan
