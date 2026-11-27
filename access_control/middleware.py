"""Deny-by-default boundary, also covering routes without auth dependencies."""
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware

from access_control.service import is_public, request_path
from auth import NeedsLogin, authenticate
from auth_handlers import needs_login_handler
from integrations.supabase_auth import AuthUnavailable, InvalidSession

UNSAFE_METHODS_EXEMPT = frozenset({'GET', 'HEAD', 'OPTIONS'})


class AccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, templates):
        super().__init__(app)
        self.templates = templates

    async def dispatch(self, request: Request, call_next):
        path = request_path(request)
        is_api = path.startswith('/api/')

        # Cookies are SameSite=Lax; writes from another origin are refused outright.
        if request.method not in UNSAFE_METHODS_EXEMPT:
            origin = request.headers.get('origin')
            expected = urlsplit(str(request.url))
            if origin and origin.rstrip('/') != expected.scheme + '://' + expected.netloc:
                return JSONResponse({'detail': 'Cross-origin request rejected'}, status_code=403)

        if is_public(path, request.method):
            return await call_next(request)

        try:
            identity = await run_in_threadpool(authenticate, request)
        except InvalidSession:
            if is_api or request.method not in {'GET', 'HEAD'}:
                return JSONResponse({'detail': 'Unauthorized'}, status_code=401)
            return await needs_login_handler(request, NeedsLogin())
        except AuthUnavailable:
            return JSONResponse({'detail': 'Сервіс авторизації недоступний. Перевірте конфігурацію Supabase.'},
                                status_code=503)

        if not identity.allowed:
            if is_api or request.method not in {'GET', 'HEAD'}:
                return JSONResponse({'detail': 'Доступ не надано'}, status_code=403)
            return self.templates.TemplateResponse(request, 'access_denied.html', {}, status_code=403,
                                                   headers={'Cache-Control': 'no-store'})

        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        return response
