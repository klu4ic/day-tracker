"""Server-side session verification and refresh against the configured Supabase Auth server."""
import json
import urllib.error
import urllib.request


class InvalidSession(ValueError):
    pass


class AuthUnavailable(RuntimeError):
    pass


def get_user(url, anon_key, token):
    request = urllib.request.Request(
        url.rstrip('/') + '/auth/v1/user',
        headers={'apikey': anon_key, 'Authorization': 'Bearer ' + token,
                 'Accept': 'application/json'},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            user = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403):
            raise InvalidSession('Session rejected') from None
        raise AuthUnavailable('Authentication service unavailable') from None
    except (OSError, ValueError):
        raise AuthUnavailable('Authentication service unavailable') from None
    if not isinstance(user, dict) or not user.get('id') or not user.get('email'):
        raise InvalidSession('User identity missing')
    if not user.get('email_confirmed_at'):
        raise InvalidSession('Email must be confirmed')
    return {'id': str(user['id']), 'email': str(user['email']).strip().casefold()}


def refresh(url, anon_key, refresh_token):
    """Exchange a refresh token for a new session: {'access_token', 'refresh_token'}."""
    request = urllib.request.Request(
        url.rstrip('/') + '/auth/v1/token?grant_type=refresh_token',
        data=json.dumps({'refresh_token': refresh_token}).encode('utf-8'),
        headers={'apikey': anon_key, 'Authorization': 'Bearer ' + anon_key,
                 'Accept': 'application/json', 'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            session = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403):
            raise InvalidSession('Refresh rejected') from None
        raise AuthUnavailable('Authentication service unavailable') from None
    except (OSError, ValueError):
        raise AuthUnavailable('Authentication service unavailable') from None
    access_token = str((session or {}).get('access_token') or '')
    if not access_token:
        raise InvalidSession('Refresh returned no session')
    return {
        'access_token': access_token,
        'refresh_token': str(session.get('refresh_token') or refresh_token),
    }
