import datetime
import unittest
from types import SimpleNamespace

from tests.helpers import TODAY, memory_sessionmaker

YESTERDAY = TODAY - datetime.timedelta(days=1)


def task(key, target, optional=False):
    return SimpleNamespace(key=key, target=target, optional=optional)


PLAN = [task('new', 2), task('call1', 1), task('dev', 3600, optional=True)]
DONE = {'new': 2, 'call1': 1}


class ProgressRulesTest(unittest.TestCase):
    def test_day_progress_averages_required_tasks_and_caps_each(self):
        from progress import service

        self.assertEqual(service.day_progress(PLAN, {}), 0)
        self.assertEqual(service.day_progress(PLAN, {'new': 1}), 0.25)
        self.assertEqual(service.day_progress(PLAN, {'new': 5}), 0.5)
        self.assertEqual(service.day_progress(PLAN, {'dev': 3600}), 0)
        self.assertTrue(service.is_closed(PLAN, DONE))
        self.assertEqual(service.day_progress([task('dev', 3600, optional=True)], {'dev': 1}), 0)

    def test_streak_counts_today_or_continues_from_yesterday(self):
        from progress import service

        def iso(offset):
            return (TODAY - datetime.timedelta(days=offset)).isoformat()

        days = {iso(1): DONE, iso(2): DONE, iso(4): DONE}
        self.assertEqual(service.current_streak(PLAN, days, TODAY), 2)
        days[iso(0)] = DONE
        self.assertEqual(service.current_streak(PLAN, days, TODAY), 3)
        days[iso(0)] = {'new': 1}
        self.assertEqual(service.current_streak(PLAN, days, TODAY), 2)
        self.assertEqual(service.current_streak(PLAN, {iso(2): DONE}, TODAY), 0)

    def test_best_streak_needs_consecutive_dates(self):
        from progress import service

        days = {'2026-11-01': DONE, '2026-11-02': DONE, '2026-11-03': {}, '2026-11-04': DONE,
                '2026-11-10': DONE, '2026-11-11': DONE, '2026-11-12': DONE}
        self.assertEqual(service.best_streak(PLAN, days), 3)
        self.assertEqual(service.best_streak(PLAN, {}), 0)


class ProgressServiceTest(unittest.TestCase):
    def setUp(self):
        from tasks import service as tasks

        Session, engine = memory_sessionmaker()
        self.addCleanup(engine.dispose)
        self.db = Session()
        self.addCleanup(self.db.close)
        tasks.ensure_defaults(self.db, 'u1')
        tasks.ensure_defaults(self.db, 'u2')

    def test_set_value_upserts_and_hides_zeroes(self):
        from progress import service

        service.set_value(self.db, 'u1', TODAY, 'new', 2, TODAY)
        service.set_value(self.db, 'u1', TODAY, 'new', 1, TODAY)
        service.set_value(self.db, 'u1', TODAY, 'call1', 0, TODAY)
        self.assertEqual(service.days_map(self.db, 'u1', YESTERDAY, TODAY), {TODAY.isoformat(): {'new': 1}})
        self.assertEqual(service.days_map(self.db, 'u2', YESTERDAY, TODAY), {})

    def test_rejects_future_days_bad_values_and_unknown_tasks(self):
        from progress import service

        with self.assertRaises(service.ProgressError):
            service.set_value(self.db, 'u1', TODAY + datetime.timedelta(days=1), 'new', 1, TODAY)
        for value in (-1, service.MAX_VALUE + 1, 'abc'):
            with self.subTest(value=value), self.assertRaises(service.ProgressError):
                service.set_value(self.db, 'u1', TODAY, 'new', value, TODAY)
        with self.assertRaises(service.UnknownTask):
            service.set_value(self.db, 'u1', TODAY, 'nope', 1, TODAY)
        with self.assertRaises(service.ProgressError):
            service.days_map(self.db, 'u1', TODAY, YESTERDAY)

    def test_reset_day_only_touches_that_user_and_day(self):
        from progress import service

        service.set_value(self.db, 'u1', TODAY, 'new', 2, TODAY)
        service.set_value(self.db, 'u1', YESTERDAY, 'new', 2, TODAY)
        service.set_value(self.db, 'u2', TODAY, 'new', 2, TODAY)
        service.reset_day(self.db, 'u1', TODAY)
        self.assertEqual(list(service.days_map(self.db, 'u1', YESTERDAY, TODAY)), [YESTERDAY.isoformat()])
        self.assertEqual(list(service.days_map(self.db, 'u2', YESTERDAY, TODAY)), [TODAY.isoformat()])

    def test_time_is_tracked_separately_from_value(self):
        from progress import service

        service.set_value(self.db, 'u1', TODAY, 'new', 2, TODAY)
        service.set_seconds(self.db, 'u1', TODAY, 'new', 1500, TODAY)
        service.set_seconds(self.db, 'u1', TODAY, 'call1', 600, TODAY)
        service.set_value(self.db, 'u1', TODAY, 'new', 1, TODAY)
        day = TODAY.isoformat()
        # time without progress does not show up as progress, and writes never clobber each other
        self.assertEqual(service.days_map(self.db, 'u1', TODAY, TODAY), {day: {'new': 1}})
        self.assertEqual(service.time_map(self.db, 'u1', TODAY, TODAY), {day: {'new': 1500, 'call1': 600}})
        with self.assertRaises(service.ProgressError):
            service.set_seconds(self.db, 'u1', TODAY, 'new', 86_401, TODAY)
        with self.assertRaises(service.ProgressError):
            service.set_seconds(self.db, 'u1', TODAY + datetime.timedelta(days=1), 'new', 5, TODAY)
        service.reset_day(self.db, 'u1', TODAY)
        self.assertEqual(service.time_map(self.db, 'u1', TODAY, TODAY), {})

    def test_import_never_overwrites_and_skips_junk(self):
        from progress import service

        service.set_value(self.db, 'u1', YESTERDAY, 'new', 2, TODAY)
        added = service.import_days(self.db, 'u1', {
            YESTERDAY: {'new': 1, 'anal': 2, 'bogus': 5, 'call1': 0, 'call2': -3},
            TODAY: {'call1': 1},
            TODAY + datetime.timedelta(days=3): {'new': 2},
        }, TODAY)
        self.assertEqual(added, 2)
        self.assertEqual(service.days_map(self.db, 'u1', YESTERDAY, TODAY), {
            YESTERDAY.isoformat(): {'new': 2, 'anal': 2},
            TODAY.isoformat(): {'call1': 1},
        })


if __name__ == '__main__':
    unittest.main()
