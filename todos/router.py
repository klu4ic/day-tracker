import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from access_control.service import Principal
from application.router_services import TodosServices
from auth import require_api_auth
from database import get_db
from todos import service


class TodoPayload(BaseModel):
    title: str
    day: Optional[datetime.date] = None
    category: Optional[str] = None
    energy: Optional[int] = None
    minutes: Optional[int] = None
    tag: Optional[str] = None
    inbox: bool = False  # true: no day, goes to the Inbox (day is ignored)


class TodoSchedulePayload(BaseModel):
    day: Optional[datetime.date] = None  # None: back to the Inbox


class TodoChangesPayload(BaseModel):
    title: Optional[str] = None
    done: Optional[bool] = None
    category: Optional[str] = None
    energy: Optional[int] = None  # 0 clears
    minutes: Optional[int] = None  # 0 clears
    tag: Optional[str] = None  # "" clears


class TodoOrderPayload(BaseModel):
    day: Optional[datetime.date] = None  # None: the Inbox
    ids: List[int]


def serialize(todo) -> dict:
    return {
        "id": todo.id,
        "title": todo.title,
        "category": todo.category,
        "day": todo.day.isoformat() if todo.day else None,
        "original_day": todo.original_day.isoformat() if todo.original_day else None,
        "carry_count": int(todo.carry_count or 0),
        "energy": todo.energy,
        "minutes": todo.minutes,
        "tag": todo.tag,
        "done": todo.done_at is not None,
    }


def _http_error(exc: service.TodoError) -> HTTPException:
    if isinstance(exc, service.TodoNotFound):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=422, detail=str(exc))


def create_router(services: TodosServices):
    router = APIRouter()

    def today() -> datetime.date:
        return services.now_local().date()

    @router.get("/api/todos")
    def list_todos(day: Optional[datetime.date] = None, identity: Principal = Depends(require_api_auth),
                   db: Session = Depends(get_db)):
        now = today()
        return [serialize(t) for t in service.list_for_day(db, identity.user_id, day or now, now)]

    @router.get("/api/todos/tags")
    def list_tags(identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        return service.list_tags(db, identity.user_id)

    @router.get("/api/todos/inbox")
    def list_inbox(identity: Principal = Depends(require_api_auth), db: Session = Depends(get_db)):
        return [serialize(t) for t in service.list_inbox(db, identity.user_id)]

    @router.post("/api/todos", status_code=201)
    def add_todo(body: TodoPayload, identity: Principal = Depends(require_api_auth),
                 db: Session = Depends(get_db)):
        now = today()
        try:
            todo = service.add(db, identity.user_id, body.title, None if body.inbox else (body.day or now), now,
                               category=body.category, energy=body.energy, minutes=body.minutes, tag=body.tag)
        except service.TodoError as exc:
            raise _http_error(exc)
        return serialize(todo)

    @router.patch("/api/todos/{todo_id}")
    def update_todo(todo_id: int, body: TodoChangesPayload, identity: Principal = Depends(require_api_auth),
                    db: Session = Depends(get_db)):
        try:
            todo = service.update(db, identity.user_id, todo_id, services.now_local(),
                                  title=body.title, done=body.done, category=body.category,
                                  energy=body.energy, minutes=body.minutes, tag=body.tag)
        except service.TodoError as exc:
            raise _http_error(exc)
        return serialize(todo)

    @router.post("/api/todos/{todo_id}/postpone")
    def postpone_todo(todo_id: int, identity: Principal = Depends(require_api_auth),
                      db: Session = Depends(get_db)):
        try:
            todo = service.postpone(db, identity.user_id, todo_id, today())
        except service.TodoError as exc:
            raise _http_error(exc)
        return serialize(todo)

    @router.post("/api/todos/{todo_id}/schedule")
    def schedule_todo(todo_id: int, body: TodoSchedulePayload, identity: Principal = Depends(require_api_auth),
                      db: Session = Depends(get_db)):
        try:
            todo = service.schedule(db, identity.user_id, todo_id, body.day, today())
        except service.TodoError as exc:
            raise _http_error(exc)
        return serialize(todo)

    @router.delete("/api/todos/{todo_id}", status_code=204)
    def delete_todo(todo_id: int, identity: Principal = Depends(require_api_auth),
                    db: Session = Depends(get_db)):
        try:
            service.delete(db, identity.user_id, todo_id)
        except service.TodoError as exc:
            raise _http_error(exc)

    @router.put("/api/todos/order")
    def reorder_todos(body: TodoOrderPayload, identity: Principal = Depends(require_api_auth),
                      db: Session = Depends(get_db)):
        return [serialize(t) for t in service.reorder(db, identity.user_id, body.day, body.ids[:200])]

    return router
