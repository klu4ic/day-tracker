from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

PROJECT_DIR = Path(__file__).resolve().parent.parent


def _config() -> Config:
    config = Config(str(PROJECT_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_DIR / "migrations"))
    return config


def upgrade_schema(engine) -> None:
    """Bring a database to Alembic head (used by tests and first-time setup)."""
    config = _config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def verify_schema_current(engine) -> None:
    """Fail startup with an actionable message when migrations were not run."""
    expected_revision = ScriptDirectory.from_config(_config()).get_current_head()
    with engine.connect() as connection:
        current_revision = MigrationContext.configure(connection).get_current_revision()
    if current_revision != expected_revision:
        raise RuntimeError(
            "Database schema is not current: expected "
            f"{expected_revision}, found {current_revision or 'no revision'}. "
            "Run: env/bin/alembic upgrade head"
        )


def prepare_runtime_database(engine) -> None:
    """Validate the deployed schema. Startup never applies migrations."""
    verify_schema_current(engine)
