import unittest

from tests.helpers import NOW, memory_sessionmaker


class TasksServiceTest(unittest.TestCase):
    def setUp(self):
        Session, engine = memory_sessionmaker()
        self.addCleanup(engine.dispose)
        self.db = Session()
        self.addCleanup(self.db.close)

    def test_new_user_gets_default_plan_once(self):
        from tasks import service

        tasks = service.list_tasks(self.db, 'u1')
        self.assertEqual([t.key for t in tasks], ['new', 'anal', 'order', 'add', 'dev', 'call1', 'call2'])
        dev = next(t for t in tasks if t.key == 'dev')
        self.assertEqual((dev.kind, dev.target, dev.optional), ('timer', 3600, True))
        service.ensure_defaults(self.db, 'u1')
        self.assertEqual(len(service.list_tasks(self.db, 'u1')), 7)
        self.assertEqual(service.list_tasks(self.db, 'u2')[0].owner_id, 'u2')

    def test_create_validates_and_rejects_duplicate_keys(self):
        from tasks import service

        task = service.create_task(self.db, 'u1', key='posts', name=' Пост ', kind='check', target=1)
        self.assertEqual(task.name, 'Пост')
        with self.assertRaises(service.TaskConflict):
            service.create_task(self.db, 'u1', key='posts', name='x', kind='check', target=1)
        bad = [
            dict(key='Bad Key', name='x', kind='count', target=2),
            dict(key='ok', name='x', kind='check', target=3),
            dict(key='ok', name='x', kind='weird', target=1),
            dict(key='ok', name='', kind='count', target=2),
            dict(key='ok', name='x', kind='count', target=0),
            dict(key='ok', name='x', kind='count', target=2, color='red'),
        ]
        for kwargs in bad:
            with self.subTest(**kwargs), self.assertRaises(service.TaskError):
                service.create_task(self.db, 'u1', **kwargs)

    def test_update_keeps_key_and_kind(self):
        from tasks import service

        task = service.list_tasks(self.db, 'u1')[0]
        service.update_task(self.db, 'u1', task.id, {'name': 'Нові', 'target': 3, 'color': '#29e7ff'})
        self.assertEqual((task.key, task.kind, task.name, task.target), ('new', 'count', 'Нові', 3))
        with self.assertRaises(service.TaskNotFound):
            service.update_task(self.db, 'u2', task.id, {'name': 'чужа'})

    def test_archived_task_leaves_plan_but_keeps_key_reserved(self):
        from tasks import service

        task = service.list_tasks(self.db, 'u1')[0]
        service.archive_task(self.db, 'u1', task.id, NOW)
        self.assertNotIn('new', [t.key for t in service.list_tasks(self.db, 'u1')])
        with self.assertRaises(service.TaskConflict):
            service.create_task(self.db, 'u1', key='new', name='x', kind='count', target=2)

    def test_reorder_ignores_foreign_ids(self):
        from tasks import service

        ids = [t.id for t in service.list_tasks(self.db, 'u1')]
        result = service.reorder(self.db, 'u1', list(reversed(ids)) + [9999])
        self.assertEqual([t.id for t in result], list(reversed(ids)))


if __name__ == '__main__':
    unittest.main()
