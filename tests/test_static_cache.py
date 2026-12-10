import importlib.util
import tempfile
import unittest
from pathlib import Path

DEPENDENCIES_AVAILABLE = bool(importlib.util.find_spec('fastapi'))


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, 'FastAPI is required')
class StaticCacheTest(unittest.TestCase):
    def test_version_changes_with_any_file(self):
        from web.static import compute_static_version

        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'js').mkdir()
            f = Path(d) / 'js' / 'a.js'
            f.write_text('one')
            first = compute_static_version(d)
            self.assertEqual(first, compute_static_version(d))
            f.write_text('two')
            self.assertNotEqual(first, compute_static_version(d))

    def test_cache_headers(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from web.static import LONG_CACHE, REVALIDATE, CachedStaticFiles

        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'a.js').write_text('x')
            app = FastAPI()
            app.mount('/static', CachedStaticFiles(directory=d), name='static')
            client = TestClient(app)
            self.assertEqual(client.get('/static/a.js?v=abc').headers['cache-control'], LONG_CACHE)
            self.assertEqual(client.get('/static/a.js').headers['cache-control'], REVALIDATE)


if __name__ == '__main__':
    unittest.main()
