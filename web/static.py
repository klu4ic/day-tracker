"""Static files with cache rules that survive deploys.

Pages link static files with ?v=<hash of all static files>, so a deploy that changes any file
changes every URL. Versioned URLs may be cached for a year; anything else (icons, the manifest,
a module loaded without ?v) must be revalidated with the server before each use.
"""
import hashlib
from pathlib import Path

from fastapi.staticfiles import StaticFiles

LONG_CACHE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"


def compute_static_version(directory: str = "static") -> str:
    """Short hash of every file's path and content under `directory`."""
    digest = hashlib.sha256()
    root = Path(directory)
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


class CachedStaticFiles(StaticFiles):
    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        versioned = b"v=" in scope.get("query_string", b"")
        response.headers["Cache-Control"] = LONG_CACHE if versioned else REVALIDATE
        return response
