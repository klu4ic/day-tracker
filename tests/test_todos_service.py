import datetime
import unittest

from tests.helpers import NOW, TODAY, memory_sessionmaker

DAY = datetime.timedelta(days=1)


class TodosServiceTest(unittest.TestCase):
    def setUp(self):
        Session, engine = memory_sessionmaker()
        self.addCleanup(engine.dispose)
        self.db = Session()
        self.addCleanup(self.db.close)

    def titles(self, day, today=TODAY, owner='u1'):
        from todos import service

        return [(t.title, t.done_at is not None) for t in service.list_for_day(self.db, owner, day, today)]

    def test_add_list_and_finish(self):
        from todos import service

        first = service.add(self.db, 'u1', '  Відправити   рахунок ', TODAY, TODAY)
        service.add(self.db, 'u1', 'Подзвонити постачальнику', TODAY, TODAY)
        self.assertEqual(first.title, 'Відправити рахунок')
        service.update(self.db, 'u1', first.id, NOW, done=True)
        # done items go last
        self.assertEqual(self.titles(TODAY), [('Подзвонити постачальнику', False), ('Відправити рахунок', True)])
        self.assertEqual(self.titles(TODAY, owner='u2'), [])

    def test_validation(self):
        from todos import service

        for title in ('', '   ', 'x' * 201):
            with self.subTest(title=title[:5]), self.assertRaises(service.TodoError):
                service.add(self.db, 'u1', title, TODAY, TODAY)
        with self.assertRaises(service.TodoError):
            service.add(self.db, 'u1', 'вчора', TODAY - DAY, TODAY)
        with self.assertRaises(service.TodoNotFound):
            service.update(self.db, 'u2', service.add(self.db, 'u1', 'моя', TODAY, TODAY).id, NOW, done=True)

    def test_unfinished_todos_carry_over_to_today(self):
        from todos import service

        old = service.add(self.db, 'u1', 'стара', TODAY - 2 * DAY, TODAY - 2 * DAY)
        done = service.add(self.db, 'u1', 'зроблена', TODAY - DAY, TODAY - DAY)
        service.update(self.db, 'u1', done.id, NOW, done=True)
        service.add(self.db, 'u1', 'сьогоднішня', TODAY, TODAY)

        self.assertEqual(self.titles(TODAY), [('сьогоднішня', False), ('стара', False)])
        self.db.refresh(old)
        self.assertEqual((old.day, old.original_day, old.carry_count), (TODAY, TODAY - 2 * DAY, 1))
        # the finished one stays in its own day, the moved one is gone from the past
        self.assertEqual(self.titles(TODAY - DAY), [('зроблена', True)])
        self.assertEqual(self.titles(TODAY - 2 * DAY), [])
        # carrying again on the next day counts again
        self.assertEqual(self.titles(TODAY + DAY, today=TODAY + DAY)[-1], ('стара', False))
        self.db.refresh(old)
        self.assertEqual(old.carry_count, 2)

    def test_postpone_moves_to_next_day(self):
        from todos import service

        todo = service.add(self.db, 'u1', 'потім', TODAY, TODAY)
        service.postpone(self.db, 'u1', todo.id, TODAY)
        self.assertEqual((todo.day, todo.carry_count), (TODAY + DAY, 1))
        self.assertEqual(self.titles(TODAY), [])
        self.assertEqual(self.titles(TODAY + DAY), [('потім', False)])
        service.postpone(self.db, 'u1', todo.id, TODAY)
        self.assertEqual(todo.day, TODAY + 2 * DAY)

        service.update(self.db, 'u1', todo.id, NOW, done=True)
        with self.assertRaises(service.TodoError):
            service.postpone(self.db, 'u1', todo.id, TODAY)

    def test_reopen_and_delete(self):
        from todos import service

        todo = service.add(self.db, 'u1', 'x', TODAY, TODAY)
        service.update(self.db, 'u1', todo.id, NOW, done=True)
        service.update(self.db, 'u1', todo.id, NOW, done=False, title='нова назва')
        self.assertEqual((todo.title, todo.done_at), ('нова назва', None))
        service.delete(self.db, 'u1', todo.id)
        self.assertEqual(self.titles(TODAY), [])

    def test_category_defaults_to_personal_and_can_change(self):
        from todos import service

        plain = service.add(self.db, 'u1', 'купити хліб', TODAY, TODAY)
        work = service.add(self.db, 'u1', 'звіт', TODAY, TODAY, category='work')
        self.assertEqual((plain.category, work.category), ('personal', 'work'))
        with self.assertRaises(service.TodoError):
            service.add(self.db, 'u1', 'x', TODAY, TODAY, category='hobby')
        service.update(self.db, 'u1', plain.id, NOW, category='work')
        self.assertEqual(plain.category, 'work')
        with self.assertRaises(service.TodoError):
            service.update(self.db, 'u1', plain.id, NOW, category='hobby')
        # carry-over keeps the category
        old = service.add(self.db, 'u1', 'стара робоча', TODAY - DAY, TODAY - DAY, category='work')
        service.list_for_day(self.db, 'u1', TODAY, TODAY)
        self.db.refresh(old)
        self.assertEqual((old.day, old.category), (TODAY, 'work'))


if __name__ == '__main__':
    unittest.main()
