import asyncio
import logging

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse

from access_control.service import request_path
from auth import ACCESS_COOKIE, REFRESH_COOKIE, NeedsLogin, supabase_settings, verify_token
from integrations import supabase_auth
from integrations.supabase_auth import AuthUnavailable, InvalidSession

logger = logging.getLogger(__name__)

ACCESS_MAX_AGE = 60 * 60 * 24 * 7
REFRESH_MAX_AGE = 60 * 60 * 24 * 30


def set_session_cookies(response, request: Request, access_token: str, refresh_token: str = '') -> None:
    secure = request.url.scheme == 'https'
    response.set_cookie(ACCESS_COOKIE, access_token, httponly=True, samesite='lax',
                        secure=secure, path='/', max_age=ACCESS_MAX_AGE)
    if refresh_token:
        response.set_cookie(REFRESH_COOKIE, refresh_token, httponly=True, samesite='lax',
                            secure=secure, path='/', max_age=REFRESH_MAX_AGE)
    else:
        response.delete_cookie(REFRESH_COOKIE, path='/')


def clear_session_cookies(response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path='/')
    response.delete_cookie(REFRESH_COOKIE, path='/')


async def refresh_session(request: Request) -> dict:
    """New tokens from the refresh cookie. Raises InvalidSession / AuthUnavailable."""
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    settings = supabase_settings()
    url = str(settings.get('url') or '')
    anon_key = str(settings.get('anon_key') or '')
    if not refresh_token or not url or not anon_key:
        raise InvalidSession('No refresh token')
    session = await asyncio.to_thread(supabase_auth.refresh, url, anon_key, refresh_token)
    await asyncio.to_thread(verify_token, session['access_token'])
    return session


async def needs_login_handler(request: Request, exc: NeedsLogin):
    """Pages: try a silent refresh and come back, otherwise go to /login."""
    root = request.scope.get('root_path', '')
    try:
        session = await refresh_session(request)
    except AuthUnavailable:
        return JSONResponse({'detail': 'Сервіс авторизації недоступний. Спробуйте пізніше.'},
                            status_code=503, headers={'Cache-Control': 'no-store'})
    except InvalidSession:
        session = None
    except Exception as refresh_exc:  # never let a refresh failure become a 500 on a page
        logger.warning('Could not refresh Supabase session: %s', type(refresh_exc).__name__)
        session = None

    if session:
        target = root + request_path(request)
        if request.url.query:
            target += '?' + request.url.query
        response = RedirectResponse(url=target, status_code=302, headers={'Cache-Control': 'no-store'})
        set_session_cookies(response, request, session['access_token'], session['refresh_token'])
        return response

    response = RedirectResponse(url=root + '/login', status_code=302, headers={'Cache-Control': 'no-store'})
    clear_session_cookies(response)
    return response


def register_exception_handlers(app) -> None:
    app.add_exception_handler(NeedsLogin, needs_login_handler)
