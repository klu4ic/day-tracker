import importlib.util
import tempfile
import unittest
from pathlib import Path

DEPENDENCIES_AVAILABLE = bool(importlib.util.find_spec('sqlalchemy') and importlib.util.find_spec('alembic'))


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, 'SQLAlchemy and Alembic are required for migration tests')
class MigrationIntegrationTest(unittest.TestCase):
    def setUp(self):
        from sqlalchemy import create_engine

        self.directory = tempfile.TemporaryDirectory()
        self.engine = create_engine(f"sqlite:///{Path(self.directory.name) / 'test.db'}",
                                    connect_args={'check_same_thread': False})

    def tearDown(self):
        self.engine.dispose()
        self.directory.cleanup()

    def test_fresh_database_reaches_head_and_matches_models(self):
        from alembic.autogenerate import compare_metadata
        from alembic.runtime.migration import MigrationContext
        from sqlalchemy import inspect

        import models  # noqa: F401
        from database import Base
        from migrations.bootstrap import upgrade_schema, verify_schema_current

        upgrade_schema(self.engine)
        verify_schema_current(self.engine)
        self.assertTrue({'tasks', 'day_entries'} <= set(inspect(self.engine).get_table_names()))
        with self.engine.connect() as connection:
            diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
        self.assertEqual(diff, [], 'models.py and migrations disagree')

    def test_startup_refuses_unmigrated_database(self):
        from migrations.bootstrap import verify_schema_current

        with self.assertRaises(RuntimeError):
            verify_schema_current(self.engine)


if __name__ == '__main__':
    unittest.main()
