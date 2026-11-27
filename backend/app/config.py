from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """All settings come from env vars with the DT_ prefix or backend/.env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_prefix="DT_",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{BACKEND_DIR / 'data' / 'day_tracker.db'}"
    frontend_dir: Path = PROJECT_DIR / "frontend"

    cookie_name: str = "dt_session"
    cookie_secure: bool = True  # set False only for local http development
    session_days: int = 60

    login_max_attempts: int = 10
    login_window_sec: int = 900

    debug: bool = False  # enables /api/docs


@lru_cache
def get_settings() -> Settings:
    return Settings()
