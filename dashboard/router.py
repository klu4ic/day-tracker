from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from application.router_services import DashboardServices


def create_router(services: DashboardServices):
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    async def tracker_page(request: Request):
        return services.templates.TemplateResponse(request, "tracker.html", {})

    return router
