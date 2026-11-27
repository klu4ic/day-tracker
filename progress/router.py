import datetime
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from access_control.service import Principal
from application.router_services import ProgressServices
from auth import require_api_auth
from database import get_db
from progress import service
from tasks import service as task_service


class ValuePayload(BaseModel):
    value: int


class SecondsPayload(BaseModel):
    seconds: int


class ImportPayload(BaseModel):
    days: Dict[datetime.date, Dict[str, int]]


def _http_error(exc: service.ProgressError) -> HTTPException:
    if isinstance(exc, service.UnknownTask):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=422, detail=str(exc))


def create_router(services: ProgressServices):
    router = APIRouter()

    def today() -> datetime.date:
        return services.now_local().date()

    @router.get("/api/days")
    def list_days(start: Optional[datetime.date] = None, end: Optional[datetime.date] = None,
                  identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        end = end or today()
        start = start or end - datetime.timedelta(days=service.DEFAULT_RANGE_DAYS)
        try:
            return service.days_map(db, identity.user_id, start, end)
        except service.ProgressError as exc:
            raise _http_error(exc)

    @router.get("/api/days/time")
    def list_time(start: Optional[datetime.date] = None, end: Optional[datetime.date] = None,
                  identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        end = end or today()
        start = start or end - datetime.timedelta(days=service.DEFAULT_RANGE_DAYS)
        try:
            return service.time_map(db, identity.user_id, start, end)
        except service.ProgressError as exc:
            raise _http_error(exc)

    @router.put("/api/days/{day}/{task_key}/time")
    def set_time(day: datetime.date, task_key: str, body: SecondsPayload,
                 identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        try:
            seconds = service.set_seconds(db, identity.user_id, day, task_key, body.seconds, today())
        except service.ProgressError as exc:
            raise _http_error(exc)
        return {"day": day.isoformat(), "task_key": task_key, "seconds": seconds}

    @router.get("/api/days/summary")
    def days_summary(identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        now = today()
        tasks = task_service.list_tasks(db, identity.user_id)
        days = service.days_map(db, identity.user_id, now - datetime.timedelta(days=service.MAX_RANGE_DAYS), now)
        return service.summary(tasks, days, now)

    @router.put("/api/days/{day}/{task_key}")
    def set_value(day: datetime.date, task_key: str, body: ValuePayload,
                  identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        try:
            value = service.set_value(db, identity.user_id, day, task_key, body.value, today())
        except service.ProgressError as exc:
            raise _http_error(exc)
        return {"day": day.isoformat(), "task_key": task_key, "value": value}

    @router.delete("/api/days/{day}", status_code=204)
    def reset_day(day: datetime.date, identity: Principal = Depends(require_api_auth),
                  db: Session = Depends(get_db)):
        service.reset_day(db, identity.user_id, day)

    @router.post("/api/days/import")
    def import_days(body: ImportPayload, identity: Principal = Depends(require_api_auth),
                    db: Session = Depends(get_db)):
        task_service.ensure_defaults(db, identity.user_id)
        try:
            added = service.import_days(db, identity.user_id, body.days, today())
        except service.ProgressError as exc:
            raise _http_error(exc)
        return {"imported": added}

    return router
