from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import csrf_guard, current_user
from ..models import AuthSession, User, utcnow
from ..schemas import LoginIn, MeOut
from ..security import hash_password, hash_token, login_limiter, needs_rehash, new_token, verify_password
from ..services import normalize_username

router = APIRouter(prefix="/api/auth", tags=["auth"], dependencies=[Depends(csrf_guard)])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=MeOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> User:
    settings = get_settings()
    ip = _client_ip(request)
    if login_limiter.blocked(ip, settings.login_max_attempts, settings.login_window_sec):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Забагато спроб, спробуй пізніше")

    user = db.scalar(select(User).where(User.username == normalize_username(body.username)))
    if not verify_password(user.password_hash if user else None, body.password) or user is None:
        login_limiter.hit(ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Невірний логін або пароль")

    login_limiter.reset(ip)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    now = utcnow()
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    token = new_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(days=settings.session_days),
        )
    )
    db.commit()

    response.set_cookie(
        settings.cookie_name,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    settings = get_settings()
    token = request.cookies.get(settings.cookie_name)
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        db.commit()
    response.delete_cookie(settings.cookie_name, path="/")


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)) -> User:
    return user
