import datetime
import mimetypes
import os
from zoneinfo import ZoneInfo

from fastapi import FastAPI

from access_control.middleware import AccessMiddleware
from application import router_services
from application.lifespan import create_application_lifespan
from auth_handlers import register_exception_handlers
from auth_router import create_router as create_auth_router
from dashboard.router import create_router as create_dashboard_router
from progress.router import create_router as create_progress_router
from tasks.router import create_router as create_tasks_router
from todos.router import create_router as create_todos_router
from web.static import CachedStaticFiles
from web.templates import create_templates

KYIV_TZ = ZoneInfo("Europe/Kyiv")
# Not in every system mime table; browsers want this type for the home-screen app manifest.
mimetypes.add_type("application/manifest+json", ".webmanifest")


def _kyiv_now() -> datetime.datetime:
    return datetime.datetime.now(KYIV_TZ).replace(tzinfo=None)


app = FastAPI(
    title="Day Tracker",
    lifespan=create_application_lifespan(),
    docs_url=None,
    redoc_url=None,
)
register_exception_handlers(app)
app.mount("/static", CachedStaticFiles(directory="static"), name="static")
templates = create_templates()
app.add_middleware(AccessMiddleware, templates=templates)

app.include_router(create_auth_router(templates))
app.include_router(create_dashboard_router(router_services.DashboardServices(templates=templates)))
app.include_router(create_tasks_router())
app.include_router(create_progress_router(router_services.ProgressServices(now_local=_kyiv_now)))
app.include_router(create_todos_router(router_services.TodosServices(now_local=_kyiv_now)))


if __name__ == "__main__":
    import uvicorn
    # 8092 is erp, 8093 is sd_agent.
    uvicorn.run("app:app", host="127.0.0.1", port=int(os.environ.get("DAY_TRACKER_PORT", "8094")),
                root_path=os.environ.get("APP_ROOT_PATH", "").rstrip("/"), reload=False)
