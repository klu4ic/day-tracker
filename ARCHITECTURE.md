# Day Tracker architecture

## Overview

`day-tracker` ("Пульт дня") is a personal daily-work tracker: a fixed plan of daily tasks, progress per day, a streak of fully closed days and a 3D "reactor" that visualises the day. It is a small FastAPI modular monolith built on the same conventions as `erp`: SQLite through SQLAlchemy, Alembic migrations, server-rendered pages, Supabase sign-in.

Current domain behavior is documented in `BUSINESS_RULES.md`.

## Runtime flow

```text
nginx day.ecomtools.com.ua /
        |
        v
FastAPI app.py :8094
        |
        +-- AccessMiddleware (deny by default, Origin check on writes)
        +-- routers -> services -> repositories -> SQLAlchemy -> day_tracker.db
        +-- auth -> integrations/supabase_auth -> Supabase Auth (same project as erp)
        +-- templates + static files
        +-- lifespan -> schema revision check
```

`app.py` is the composition root. It constructs router dependency containers, includes routers, registers exception handlers, mounts static files and configures the lifespan.

## Package responsibilities

| Location | Responsibility |
| --- | --- |
| `app.py` | FastAPI construction and dependency wiring only |
| `application/` | Lifespan and typed router dependency containers |
| `config.py` | `config.json` merged over defaults (Supabase keys, allowed emails) |
| `database.py`, `models.py` | Engine, session factory and ORM models |
| `auth.py` | Session extraction and the bounded verified-identity cache |
| `auth_handlers.py` | Session cookies, silent refresh, redirect to `/login` |
| `auth_router.py` | `/login`, `/logout`, session/refresh endpoints, public Supabase config, `/healthz` |
| `access_control/` | Who may use the tracker; deny-by-default middleware |
| `integrations/supabase_auth.py` | Supabase Auth HTTP client (verify user, refresh session) |
| `tasks/` | Daily task definitions: defaults, validation, create/update/archive/reorder |
| `progress/` | Day values, reset, import from the browser, progress and streak rules |
| `todos/` | One-off todos per day and the Inbox (todos without a day): add, finish, edit, schedule, postpone, automatic carry-over of unfinished ones |
| `dashboard/` | The tracker page |
| `web/` | Shared template setup and helpers |
| `templates/`, `static/` | Jinja pages, CSS and ES-module scripts: `tracker.js` (plan and day), `todos.js`, `inbox.js` (todos without a day), `todo-meta.js` (energy/time/tag badges), `plan.js` (plan editor), `sound.js` (Web Audio clock sounds), `reactor.js` (Three.js) |
| `migrations/` | Alembic environment, revisions and schema check |
| `tests/` | Unit, API, migration and startup smoke tests |
| `extra/` | systemd unit and nginx example |

## Dependency direction

Routers call services. Services use repositories, models and pure helpers. `progress` may read `tasks` (task keys and targets); `tasks` never imports `progress`. `todos` is independent of both. Integrations do not depend on routers. Nothing imports `app.py`.

## Data model

- `tasks`: one row per task of a user (`owner_id` = Supabase user id). `key` is unique per user and immutable; tasks are archived, never deleted.
- `day_entries`: the value of one task on one day (`task_id + day` unique). Count tasks store pieces, check tasks 0/1, timer tasks seconds. `seconds` is time tracked with the play button for non-timer tasks; value and seconds are written independently.
- `todos`: one-off items. `day` is the day an item is currently planned for (`NULL` = in the Inbox), `original_day` the first one (`NULL` until it gets a day), `carry_count` how many times it moved. Carry-over happens lazily when today's list is requested, so no scheduler is needed.

Every query is scoped by `owner_id`, so several allowed accounts never see each other's data.

## Authentication

The login page signs in against Supabase directly (email + password), then posts the token to `/api/auth/session`. The server verifies it with Supabase and stores `sb-access-token` and `sb-refresh-token` as httpOnly, SameSite=Lax cookies. Pages refresh an expired access token silently; scripts call `/api/auth/refresh` once on a 401 and retry. Access is granted only to emails listed in `config.json` → `access_control.emails`.

## Database lifecycle

- Revisions live in `migrations/versions/`. Current head: `20261210_02`.
- `20261127_01` creates `tasks` and `day_entries`; `20261127_02` adds `todos`; `20261127_03` adds `day_entries.seconds` (plain `ADD COLUMN`, no rebuild); `20261205_01` adds `todos.category`; `20261210_01` makes `todos.day`/`original_day` nullable for the Inbox (batch mode: SQLite rebuilds the table); `20261210_02` adds `todos.energy`, `minutes`, `tag` (plain `ADD COLUMN`).
- Deployment runs `alembic upgrade head` explicitly; startup verifies the revision and refuses to start otherwise.

## Testing strategy

- Service tests run against an in-memory SQLite database.
- API tests run the real app with Supabase and the database replaced.
- Migration tests build a fresh database file and compare it with `models.py`.
- `startup_smoke.py` imports the application and checks required routes.

## Adding a feature

1. Choose or create the owning domain package.
2. Put rules in a service and reusable queries in a repository.
3. Add a thin router endpoint and wire it in `app.py`.
4. Add tests; add an Alembic revision if models change.
5. Update `BUSINESS_RULES.md`, run the full suite and the smoke check.
