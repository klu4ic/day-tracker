from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from access_control.service import Principal
from auth import require_api_auth
from database import get_db
from models import utcnow
from tasks import service
from web.payloads import payload_dict


class TaskPayload(BaseModel):
    name: str
    key: Optional[str] = None
    kind: str
    target: int
    hint: str = ""
    optional: bool = False
    color: str = "#ff2bd6"
    icon: str = "dot"


class TaskChangesPayload(BaseModel):
    name: Optional[str] = None
    hint: Optional[str] = None
    target: Optional[int] = None
    optional: Optional[bool] = None
    color: Optional[str] = None
    icon: Optional[str] = None


class TaskOrderPayload(BaseModel):
    ids: List[int]


def serialize(task) -> dict:
    return {
        "id": task.id, "key": task.key, "name": task.name, "hint": task.hint,
        "kind": task.kind, "target": task.target, "optional": bool(task.optional),
        "color": task.color, "icon": task.icon, "position": task.position,
    }


def _http_error(exc: service.TaskError) -> HTTPException:
    if isinstance(exc, service.TaskNotFound):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, service.TaskConflict):
        return HTTPException(status_code=409, detail=str(exc))
    return HTTPException(status_code=422, detail=str(exc))


def create_router():
    router = APIRouter()

    @router.get("/api/tasks")
    def list_tasks(identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        return [serialize(task) for task in service.list_tasks(db, identity.user_id)]

    @router.post("/api/tasks", status_code=201)
    def create_task(body: TaskPayload, identity: Principal = Depends(require_api_auth),
                    db: Session = Depends(get_db)):
        try:
            task = service.create_task(db, identity.user_id, **payload_dict(body))
        except service.TaskError as exc:
            raise _http_error(exc)
        return serialize(task)

    @router.patch("/api/tasks/{task_id}")
    def update_task(task_id: int, body: TaskChangesPayload, identity: Principal = Depends(require_api_auth),
                    db: Session = Depends(get_db)):
        changes = {key: value for key, value in payload_dict(body, exclude_unset=True).items() if value is not None}
        try:
            task = service.update_task(db, identity.user_id, task_id, changes)
        except service.TaskError as exc:
            raise _http_error(exc)
        return serialize(task)

    @router.delete("/api/tasks/{task_id}", status_code=204)
    def archive_task(task_id: int, identity: Principal = Depends(require_api_auth),
                     db: Session = Depends(get_db)):
        try:
            service.archive_task(db, identity.user_id, task_id, utcnow())
        except service.TaskError as exc:
            raise _http_error(exc)

    @router.put("/api/tasks/order")
    def reorder(body: TaskOrderPayload, identity: Principal = Depends(require_api_auth),
                db: Session = Depends(get_db)):
        return [serialize(task) for task in service.reorder(db, identity.user_id, body.ids[:100])]

    return router
