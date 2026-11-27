import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
# Used to spend the same time on unknown usernames as on wrong passwords.
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Only the hash of a session token is stored, so a leaked DB can't be used to log in."""
    return hashlib.sha256(token.encode()).hexdigest()


class LoginLimiter:
    """In-memory failed-login throttle per client IP (enough for a single process)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def blocked(self, ip: str, max_attempts: int, window: int) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[ip]
            while q and now - q[0] > window:
                q.popleft()
            return len(q) >= max_attempts

    def hit(self, ip: str) -> None:
        with self._lock:
            self._hits[ip].append(time.monotonic())

    def reset(self, ip: str) -> None:
        with self._lock:
            self._hits.pop(ip, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


login_limiter = LoginLimiter()
