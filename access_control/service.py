"""Who may use the tracker. Access is decided locally, never from editable user metadata."""
import posixpath
from dataclasses import dataclass

from config import config

PUBLIC_PATHS = frozenset({
    '/login',
    '/logout',
    '/api/auth/session',
    '/api/auth/refresh',
    '/api/public/supabase_config',
    '/healthz',
})


@dataclass(frozen=True)
class Principal:
    user_id: str
    email: str
    allowed: bool


def normalize_email(value) -> str:
    return str(value or '').strip().casefold()


def allowed_emails() -> set:
    """Only emails listed in config.json may use the tracker; an empty list admits nobody."""
    emails = config.data.get('access_control', {}).get('emails', [])
    return {normalize_email(email) for email in emails if email}


def principal(user: dict) -> Principal:
    email = normalize_email(user['email'])
    return Principal(str(user['id']), email, email in allowed_emails())


def request_path(request) -> str:
    path = request.scope.get('path', '/')
    root = request.scope.get('root_path', '').rstrip('/')
    if root and (path == root or path.startswith(root + '/')):
        path = path[len(root):] or '/'
    return posixpath.normpath('/' + path.lstrip('/'))


def is_public(path: str, method: str) -> bool:
    if path in PUBLIC_PATHS:
        return True
    return method in {'GET', 'HEAD'} and path.startswith('/static/')
