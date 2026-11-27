import importlib.util
import unittest

DEPENDENCIES_AVAILABLE = bool(importlib.util.find_spec('fastapi'))


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, 'FastAPI is required for the smoke check')
class StartupSmokeTest(unittest.TestCase):
    def test_required_routes_are_registered(self):
        import startup_smoke

        self.assertTrue(startup_smoke.REQUIRED_ROUTES <= startup_smoke.run())


if __name__ == '__main__':
    unittest.main()
