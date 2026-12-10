# Development instructions

These instructions apply to the entire `day-tracker` directory.

Read `ARCHITECTURE.md` for system boundaries and `BUSINESS_RULES.md` for current domain behavior before changing application logic. The project follows the same conventions as `erp`.

## Runtime and compatibility

- Production runs Python 3.9. Keep all source code and type annotations compatible with Python 3.9 (`Optional[...]`, not `X | None`).
- The application is a FastAPI modular monolith backed by SQLAlchemy and SQLite.
- It is deployed by systemd, listens on `127.0.0.1:8094`, and is exposed by nginx at `day.ecomtools.com.ua`.
- Do not hard-code a URL prefix into application routes; templates and scripts use `root_path`.
- Do not commit `day_tracker.db`, `config.json`, secrets, virtual environments, caches, or database backups.

## Architecture rules

- Keep `app.py` as the composition root: create the FastAPI application, wire dependencies, and include routers there. No business logic or SQL in it.
- Put features in domain packages (`tasks/`, `progress/`, `todos/`, `dashboard/`).
- Keep HTTP parsing, HTTP errors and template responses in `router.py`.
- Put business rules and use-case logic in `service.py`. Services raise domain errors; routers map them to HTTP codes.
- Put reusable SQLAlchemy queries in `repository.py`.
- Put third-party clients in `integrations/`.
- Pass substantial router dependencies through typed, frozen dataclasses in `application/router_services.py`.
- Every query is scoped by the signed-in user's `owner_id`. Never return or change another user's rows.
- Avoid circular imports. Domain modules must not import `app.py`.

## Database and migrations

- `models.py` is the current ORM model definition.
- Every schema change needs a new Alembic revision in `migrations/versions/` named `YYYYMMDD_NN_description.py`.
- Never add startup-time `ALTER TABLE` statements. Startup only verifies that the database is at head.
- Run migrations explicitly before restarting the service: `env/bin/alembic upgrade head`.
- Never edit a migration that has already been applied in production.
- Back up `day_tracker.db` before any production schema migration.

## Tests

- Put every automated test in `tests/` and name it `test_*.py`.
- Add or update tests with every behavior change and bug fix; update `BUSINESS_RULES.md` whenever a rule changes.
- Business logic gets unit tests without FastAPI startup or network access (`tests/helpers.memory_sessionmaker`).
- Mock Supabase. Tests must not depend on live services or touch `day_tracker.db`.
- Run the complete suite and the smoke check from the application directory:
  `env/bin/python -m unittest discover -s tests -p 'test_*.py'` and `env/bin/python startup_smoke.py`.

## Frontend

- Pages are Jinja templates in `templates/`; scripts and styles live in `static/` as ES modules and plain CSS.
- Progress and streak rules exist in `progress/service.py` and are mirrored in `static/js/tracker.js` for instant feedback. Change both together.
- `STATIC_VERSION` is a hash of `static/`, computed at startup; link static files with `?v={{ static_version }}` (ES module imports go through the import map in `tracker.html`). Versioned URLs are cached for a year, unversioned ones are revalidated (`web/static.py`).
