"""Read-only startup smoke check for deployed and CI environments."""

import importlib

REQUIRED_ROUTES = {
    "/",
    "/login",
    "/logout",
    "/healthz",
    "/api/auth/session",
    "/api/auth/refresh",
    "/api/auth/me",
    "/api/public/supabase_config",
    "/api/tasks",
    "/api/tasks/{task_id}",
    "/api/tasks/order",
    "/api/days",
    "/api/days/summary",
    "/api/days/{day}/{task_key}",
    "/api/days/{day}/{task_key}/time",
    "/api/days/time",
    "/api/days/{day}",
    "/api/days/import",
    "/api/todos",
    "/api/todos/{todo_id}",
    "/api/todos/{todo_id}/postpone",
    "/api/todos/order",
}


def validate_routes(application) -> set:
    registered = {route.path for route in application.routes if getattr(route, "path", None)}
    # Recent FastAPI versions keep included routers lazy; OpenAPI resolves their effective paths.
    if callable(getattr(application, "openapi", None)):
        registered.update(application.openapi().get("paths", {}))
    missing = REQUIRED_ROUTES - registered
    if missing:
        raise RuntimeError("Missing required routes: " + ", ".join(sorted(missing)))
    return registered


def run() -> set:
    app_module = importlib.import_module("app")
    return validate_routes(app_module.app)


if __name__ == "__main__":
    routes = run()
    print(f"Startup smoke check: OK ({len(routes)} routes registered)")
