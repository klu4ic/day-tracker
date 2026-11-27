import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from access_control.service import Principal, principal
from auth import require_api_auth, supabase_settings, verify_token
from auth_handlers import clear_session_cookies, refresh_session, set_session_cookies
from integrations.supabase_auth import AuthUnavailable, InvalidSession


class SessionPayload(BaseModel):
    token: str
    refresh_token: str = ""


def create_router(templates):
    router = APIRouter()

    @router.get("/login", response_class=HTMLResponse)
    async def login_page(request: Request):
        return templates.TemplateResponse(request, "login.html", {})

    @router.get("/logout")
    async def logout(request: Request):
        response = RedirectResponse(url=request.scope.get("root_path", "") + "/login", status_code=302)
        clear_session_cookies(response)
        return response

    @router.post("/api/auth/session")
    async def set_session(body: SessionPayload, request: Request):
        try:
            identity = principal(await asyncio.to_thread(verify_token, body.token))
        except InvalidSession:
            raise HTTPException(status_code=401, detail="Невірна або прострочена сесія")
        except AuthUnavailable:
            raise HTTPException(status_code=503, detail="Сервіс авторизації недоступний")
        if not identity.allowed:
            raise HTTPException(status_code=403, detail="Доступ до трекера не надано")
        response = JSONResponse(
            {"status": "ok", "redirect": request.scope.get("root_path", "") + "/"},
            headers={"Cache-Control": "no-store"},
        )
        set_session_cookies(response, request, body.token, body.refresh_token)
        return response

    @router.post("/api/auth/refresh")
    async def refresh(request: Request):
        """Lets the page renew an expired access token without a reload."""
        try:
            session = await refresh_session(request)
        except InvalidSession:
            raise HTTPException(status_code=401, detail="Сесія завершилась")
        except AuthUnavailable:
            raise HTTPException(status_code=503, detail="Сервіс авторизації недоступний")
        response = JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})
        set_session_cookies(response, request, session["access_token"], session["refresh_token"])
        return response

    @router.get("/api/auth/me")
    async def me(identity: Principal = Depends(require_api_auth)):
        return {"email": identity.email}

    @router.get("/api/public/supabase_config")
    async def public_supabase_config():
        settings = supabase_settings()
        return {"url": settings.get("url", ""), "anon_key": settings.get("anon_key", "")}

    @router.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    return router
