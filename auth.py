import base64
import json
import logging
import math
import time
from threading import Lock
from typing import Optional

from fastapi import HTTPException, Request

from access_control.service import Principal, principal
from config import config
from integrations.supabase_auth import AuthUnavailable, InvalidSession, get_user

logger = logging.getLogger(__name__)

ACCESS_COOKIE = 'sb-access-token'
REFRESH_COOKIE = 'sb-refresh-token'

_cache: dict = {}
_cache_lock = Lock()
_CACHE_TTL = 60


class NeedsLogin(Exception):
    pass


def supabase_settings() -> dict:
    return config.data.get('supabase', {})


def is_configured() -> bool:
    sb = supabase_settings()
    return bool(sb.get('url') and sb.get('anon_key'))


def _decode_jwt_payload(token: str) -> dict:
    parts = token.split('.')
    if len(parts) != 3:
        raise ValueError('Not a JWT (expected 3 parts)')
    b64 = parts[1] + '=' * (4 - len(parts[1]) % 4)
    return json.loads(base64.urlsafe_b64decode(b64))


def verify_token(token: str) -> dict:
    """Unverified claims are only prechecks; Supabase authenticates the identity."""
    if not is_configured():
        raise AuthUnavailable('Supabase не налаштовано')
    now = time.time()
    url = str(supabase_settings()['url']).rstrip('/')
    try:
        payload = _decode_jwt_payload(token)
        expires = float(payload.get('exp', 0))
        if not math.isfinite(expires) or expires <= now:
            raise ValueError('Token expired')
        aud = payload.get('aud')
        if aud != 'authenticated' and not (isinstance(aud, list) and 'authenticated' in aud):
            raise ValueError('Invalid audience')
        if payload.get('iss') != url + '/auth/v1':
            raise ValueError('Invalid issuer')
    except (TypeError, AttributeError, KeyError, ValueError):
        raise InvalidSession('Invalid session') from None
    anon_key = str(supabase_settings()['anon_key'])
    key = (url, anon_key, token)
    with _cache_lock:
        cached = _cache.get(key)
        if cached and cached[0] > now:
            return dict(cached[1])
    user = get_user(url, anon_key, token)
    with _cache_lock:
        if len(_cache) >= 1024:
            _cache.clear()
        _cache[key] = (min(now + _CACHE_TTL, expires), dict(user))
    return user


def _get_token(request: Request) -> Optional[str]:
    token = request.cookies.get(ACCESS_COOKIE)
    if token:
        return token
    header = request.headers.get('Authorization', '')
    if header.startswith('Bearer '):
        return header[7:]
    return None


def authenticate(request: Request) -> Principal:
    existing = getattr(request.state, 'principal', None)
    if existing is not None:
        return existing
    if not is_configured():
        raise AuthUnavailable('Supabase не налаштовано')
    token = _get_token(request)
    if not token:
        raise InvalidSession('Session required')
    identity = principal(verify_token(token))
    request.state.principal = identity
    return identity


def require_api_auth(request: Request) -> Principal:
    """Defense in depth behind AccessMiddleware; returns the signed-in user."""
    try:
        identity = authenticate(request)
    except AuthUnavailable:
        raise HTTPException(status_code=503, detail='Сервіс авторизації недоступний')
    except InvalidSession:
        raise HTTPException(status_code=401, detail='Unauthorized')
    if not identity.allowed:
        raise HTTPException(status_code=403, detail='Доступ не надано')
    return identity
