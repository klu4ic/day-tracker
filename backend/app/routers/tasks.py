from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import csrf_guard, current_user
from ..models import Task, User, utcnow
from ..schemas import TaskCreate, TaskOrder, TaskOut, TaskUpdate

router = APIRouter(prefix="/api/tasks", tags=["tasks"], dependencies=[Depends(csrf_guard)])


def _active(user: User):
    return select(Task).where(Task.user_id == user.id, Task.archived_at.is_(None))


def _get(db: Session, user: User, task_id: int) -> Task:
    task = db.scalar(_active(user).where(Task.id == task_id))
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Задачу не знайдено")
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[Task]:
    return list(db.scalars(_active(user).order_by(Task.position, Task.id)))


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(body: TaskCreate, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Task:
    if db.scalar(select(Task.id).where(Task.user_id == user.id, Task.key == body.key)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Задача з таким ключем вже є")
    last = db.scalar(select(Task.position).where(Task.user_id == user.id).order_by(Task.position.desc()).limit(1))
    task = Task(user_id=user.id, position=(last or 0) + 1, **body.model_dump())
    db.add(task)
    db.commit()
    return task


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int, body: TaskUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> Task:
    task = _get(db, user, task_id)
    changes = body.model_dump(exclude_unset=True)
    if task.kind == "check" and changes.get("target", 1) != 1:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "check tasks have target 1")
    for field, value in changes.items():
        if value is not None:
            setattr(task, field, value)
    db.commit()
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_task(task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    """Archive: the task disappears from the plan, its history stays in the DB."""
    task = _get(db, user, task_id)
    task.archived_at = utcnow()
    db.commit()


@router.put("/order", response_model=list[TaskOut])
def reorder(body: TaskOrder, user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[Task]:
    tasks = {t.id: t for t in db.scalars(_active(user))}
    for pos, task_id in enumerate(body.ids):
        if task_id in tasks:
            tasks[task_id].position = pos
    db.commit()
    return list(db.scalars(_active(user).order_by(Task.position, Task.id)))
