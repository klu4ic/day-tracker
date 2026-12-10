import datetime
import importlib.util
import unittest
from zoneinfo import ZoneInfo

from tests.helpers import OTHER, SignedInClient

# The app reads Kyiv wall-clock time itself, so API tests use the real current day.
TODAY = datetime.datetime.now(ZoneInfo('Europe/Kyiv')).date()
FUTURE = TODAY + datetime.timedelta(days=30)

DEPENDENCIES_AVAILABLE = bool(importlib.util.find_spec('fastapi') and importlib.util.find_spec('httpx'))


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, 'FastAPI and httpx are required for API tests')
class TrackerApiTest(unittest.TestCase):
    def setUp(self):
        self.api = SignedInClient(self)

    def test_page_and_tasks(self):
        page = self.api.get('/')
        self.assertEqual(page.status_code, 200)
        self.assertIn('ПУЛЬТ', page.text)
        tasks = self.api.get('/api/tasks').json()
        self.assertEqual(len(tasks), 7)
        self.assertEqual(page.headers['cache-control'], 'no-store')

    def test_progress_round_trip(self):
        day = TODAY.isoformat()
        self.api.get('/api/tasks')
        self.assertEqual(self.api.put(f'/api/days/{day}/new', json={'value': 2}).status_code, 200)
        self.assertEqual(self.api.put(f'/api/days/{day}/call1', json={'value': 1}).status_code, 200)
        self.assertEqual(self.api.get('/api/days').json(), {day: {'new': 2, 'call1': 1}})
        self.assertEqual(self.api.get('/api/days/summary').json()['today_progress'], 0.3333)
        self.assertEqual(self.api.delete(f'/api/days/{day}').status_code, 204)
        self.assertEqual(self.api.get('/api/days').json(), {})

    def test_time_tracking(self):
        self.api.get('/api/tasks')
        r = self.api.put(f'/api/days/{TODAY}/anal/time', json={'seconds': 754})
        self.assertEqual(r.json()['seconds'], 754)
        self.assertEqual(self.api.get('/api/days/time').json(), {TODAY.isoformat(): {'anal': 754}})
        self.assertEqual(self.api.get('/api/days').json(), {})
        self.assertEqual(self.api.put(f'/api/days/{TODAY}/anal/time', json={'seconds': -1}).status_code, 422)

    def test_errors_map_to_http_codes(self):
        self.api.get('/api/tasks')
        self.assertEqual(self.api.put(f'/api/days/{FUTURE}/new', json={'value': 1}).status_code, 422)
        self.assertEqual(self.api.put(f'/api/days/{TODAY}/nope', json={'value': 1}).status_code, 404)
        dup = {'key': 'new', 'name': 'x', 'kind': 'count', 'target': 2}
        self.assertEqual(self.api.post('/api/tasks', json=dup).status_code, 409)
        self.assertEqual(self.api.patch('/api/tasks/9999', json={'name': 'x'}).status_code, 404)

    def test_custom_plan_task_gets_generated_key(self):
        self.api.get('/api/tasks')
        r = self.api.post('/api/tasks', json={'name': 'Пост в інсту', 'kind': 'check', 'target': 1})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['key'], 'c1')
        self.assertEqual(self.api.put(f'/api/days/{TODAY}/c1', json={'value': 1}).status_code, 200)

    def test_todos_round_trip(self):
        todo = self.api.post('/api/todos', json={'title': 'Відправити рахунок'}).json()
        self.assertEqual(todo['day'], TODAY.isoformat())
        self.assertEqual(self.api.patch(f"/api/todos/{todo['id']}", json={'done': True}).json()['done'], True)
        self.assertEqual(self.api.post(f"/api/todos/{todo['id']}/postpone").status_code, 422)
        other = self.api.post('/api/todos', json={'title': 'Потім'}).json()
        moved = self.api.post(f"/api/todos/{other['id']}/postpone").json()
        self.assertEqual(moved['carry_count'], 1)
        self.assertEqual([t['title'] for t in self.api.get('/api/todos').json()], ['Відправити рахунок'])
        self.assertEqual(self.api.get(f"/api/todos?day={moved['day']}").json()[0]['title'], 'Потім')
        self.assertEqual(self.api.delete(f"/api/todos/{other['id']}").status_code, 204)
        self.assertEqual(self.api.post('/api/todos', json={'title': ' '}).status_code, 422)

    def test_todo_categories(self):
        self.assertEqual(self.api.post('/api/todos', json={'title': 'Хліб'}).json()['category'], 'personal')
        work = self.api.post('/api/todos', json={'title': 'Звіт', 'category': 'work'}).json()
        self.assertEqual(work['category'], 'work')
        moved = self.api.patch(f"/api/todos/{work['id']}", json={'category': 'personal'}).json()
        self.assertEqual(moved['category'], 'personal')
        self.assertEqual(self.api.post('/api/todos', json={'title': 'x', 'category': 'hobby'}).status_code, 422)

    def test_todo_inbox(self):
        todo = self.api.post('/api/todos', json={'title': 'Колись', 'inbox': True, 'category': 'work'}).json()
        self.assertIsNone(todo['day'])
        self.assertEqual([t['title'] for t in self.api.get('/api/todos/inbox').json()], ['Колись'])
        self.assertEqual(self.api.get('/api/todos').json(), [])
        planned = self.api.post(f"/api/todos/{todo['id']}/schedule", json={'day': TODAY.isoformat()}).json()
        self.assertEqual(planned['day'], TODAY.isoformat())
        self.assertEqual(self.api.get('/api/todos/inbox').json(), [])
        back = self.api.post(f"/api/todos/{todo['id']}/schedule", json={'day': None}).json()
        self.assertIsNone(back['day'])
        self.assertEqual(self.api.post(f"/api/todos/{todo['id']}/schedule", json={'day': '2000-01-01'}).status_code, 422)

    def test_todo_details(self):
        todo = self.api.post('/api/todos', json={'title': 'Йога', 'inbox': True, 'energy': 2, 'minutes': 20,
                                                 'tag': 'здоровʼя'}).json()
        self.assertEqual((todo['energy'], todo['minutes'], todo['tag']), (2, 20, 'здоровʼя'))
        changed = self.api.patch(f"/api/todos/{todo['id']}", json={'minutes': 0, 'energy': 4}).json()
        self.assertEqual((changed['energy'], changed['minutes'], changed['tag']), (4, None, 'здоровʼя'))
        self.assertEqual(self.api.patch(f"/api/todos/{todo['id']}", json={'energy': 9}).status_code, 422)
        self.assertEqual(self.api.get('/api/todos/tags').json(), ['здоровʼя'])

    def test_import(self):
        self.api.get('/api/tasks')
        r = self.api.post('/api/days/import', json={'days': {TODAY.isoformat(): {'new': 1, 'x': 1}}})
        self.assertEqual(r.json(), {'imported': 1})


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, 'FastAPI and httpx are required for API tests')
class AccessTest(unittest.TestCase):
    def test_not_allowed_email_is_refused(self):
        api = SignedInClient(self, identity=OTHER)
        self.assertEqual(api.get('/api/tasks').status_code, 403)
        self.assertEqual(api.get('/').status_code, 403)

    def test_allow_list_admits_other_users_with_separate_data(self):
        api = SignedInClient(self, identity=OTHER, allowed_emails=[OTHER['email']])
        self.assertEqual(api.get('/api/days').json(), {})
        self.assertEqual(len(api.get('/api/tasks').json()), 7)

    def test_without_session(self):
        api = SignedInClient(self)
        api.client.cookies.clear()
        self.assertEqual(api.get('/api/tasks').status_code, 401)
        page = api.get('/', follow_redirects=False)
        self.assertEqual(page.status_code, 302)
        self.assertTrue(page.headers['location'].endswith('/login'))
        self.assertEqual(api.get('/login').status_code, 200)
        self.assertEqual(api.get('/healthz').json(), {'status': 'ok'})

    def test_home_screen_icon_is_public(self):
        api = SignedInClient(self)
        page = api.get('/').text
        self.assertIn('apple-touch-icon', page)
        self.assertIn('manifest.webmanifest', page)
        api.client.cookies.clear()
        self.assertEqual(api.get('/static/apple-touch-icon.png').status_code, 200)
        manifest = api.get('/static/manifest.webmanifest')
        self.assertEqual(manifest.status_code, 200)
        self.assertEqual(manifest.json()['display'], 'standalone')

    def test_cross_origin_writes_are_rejected(self):
        api = SignedInClient(self)
        r = api.put(f'/api/days/{TODAY}/new', json={'value': 1}, headers={'Origin': 'https://evil.example'})
        self.assertEqual(r.status_code, 403)


if __name__ == '__main__':
    unittest.main()
