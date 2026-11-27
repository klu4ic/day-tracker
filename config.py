import json
import os
import tempfile
import threading
from copy import deepcopy

_PATH = os.environ.get('DAY_TRACKER_CONFIG') or os.path.join(os.path.dirname(__file__), 'config.json')

DEFAULT: dict = {
    # Same Supabase project as erp: one login for both applications.
    'supabase': {
        'url': '',
        'anon_key': '',
    },
    'access_control': {
        # Supabase accounts allowed to use the tracker; each one sees only its own data.
        'emails': [],
    },
}


def _merge(base: dict, extra: dict) -> dict:
    result = deepcopy(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


class Config:
    """config.json merged over DEFAULT; never committed (holds Supabase keys)."""

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self.data = self._load()

    def _load(self) -> dict:
        if not os.path.exists(self.path):
            return deepcopy(DEFAULT)
        with open(self.path, encoding='utf-8') as handle:
            return _merge(DEFAULT, json.load(handle))

    def update(self, patch: dict) -> None:
        with self._lock:
            data = _merge(self.data, patch)
            directory = os.path.dirname(os.path.abspath(self.path))
            with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=directory, delete=False) as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
            os.replace(handle.name, self.path)
            self.data = data


config = Config(_PATH)
