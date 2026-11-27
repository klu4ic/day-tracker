from datetime import timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import AuthSession, User, utcnow
from .security import hash_token

CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "day-tracker"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def csrf_guard(request: Request) -> None:
    """The session cookie is SameSite=Lax; on top of that every write must carry a custom
    header, which a cross-site form or image can't send."""
    if request.method not in _SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF check failed")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    now = utcnow()
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == hash_token(token),
            AuthSession.expires_at > now,
        )
    )
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")

    # Sliding expiry, written at most twice a day.
    if now - session.last_seen_at > timedelta(hours=12):
        session.last_seen_at = now
        session.expires_at = now + timedelta(days=settings.session_days)
        db.commit()

    return session.user
