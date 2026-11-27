from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import csrf_guard, current_user
from ..models import Entry, Task, User, utcnow
from ..schemas import MAX_VALUE, EntryIn, EntryOut, ImportIn, ImportOut

router = APIRouter(prefix="/api/days", tags=["days"], dependencies=[Depends(csrf_guard)])

MAX_RANGE_DAYS = 800


def _check_day(day: date) -> None:
    # Allow +1 day of slack for time zones ahead of the server.
    if day > date.today() + timedelta(days=1):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Не можна відмічати майбутні дні")


def _task_by_key(db: Session, user: User, key: str) -> Task:
    task = db.scalar(select(Task).where(Task.user_id == user.id, Task.key == key))
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Задачу не знайдено")
    return task


@router.get("", response_model=dict[str, dict[str, int]])
def list_days(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, dict[str, int]]:
    """{ "2026-11-27": { "new": 2, "dev": 1800 }, ... } for days in [start, end]."""
    end = end or date.today() + timedelta(days=1)
    start = start or end - timedelta(days=400)
    if start > end or (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Некоректний діапазон дат")

    rows = db.execute(
        select(Entry.day, Task.key, Entry.value)
        .join(Task, Task.id == Entry.task_id)
        .where(Entry.user_id == user.id, Entry.day >= start, Entry.day <= end, Entry.value > 0)
    ).all()

    out: dict[str, dict[str, int]] = {}
    for day, key, value in rows:
        out.setdefault(day.isoformat(), {})[key] = value
    return out


@router.put("/{day}/{task_key}", response_model=EntryOut)
def set_entry(
    day: date,
    task_key: str,
    body: EntryIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> EntryOut:
    _check_day(day)
    task = _task_by_key(db, user, task_key)

    def upsert() -> None:
        entry = db.scalar(select(Entry).where(Entry.task_id == task.id, Entry.day == day))
        if entry is None:
            db.add(Entry(user_id=user.id, task_id=task.id, day=day, value=body.value))
        else:
            entry.value = body.value
            entry.updated_at = utcnow()
        db.commit()

    try:
        upsert()
    except IntegrityError:  # two requests inserted the same (task, day) at once
        db.rollback()
        upsert()

    return EntryOut(day=day, task_key=task.key, value=body.value)


@router.delete("/{day}", status_code=status.HTTP_204_NO_CONTENT)
def reset_day(day: date, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    db.execute(delete(Entry).where(Entry.user_id == user.id, Entry.day == day))
    db.commit()


@router.post("/import", response_model=ImportOut)
def import_days(body: ImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> ImportOut:
    """One-time import of progress kept in the browser. Never overwrites server data."""
    tasks = {t.key: t.id for t in db.scalars(select(Task).where(Task.user_id == user.id))}
    if not body.days:
        return ImportOut(imported=0)

    existing = set(
        db.execute(
            select(Entry.task_id, Entry.day).where(
                Entry.user_id == user.id, Entry.day.in_(list(body.days.keys()))
            )
        ).all()
    )
    limit = date.today() + timedelta(days=1)
    added = 0
    for day, values in body.days.items():
        if day > limit:
            continue
        for key, value in values.items():
            task_id = tasks.get(key)
            if task_id is None or (task_id, day) in existing:
                continue
            value = max(0, min(int(value), MAX_VALUE))
            if value == 0:
                continue
            db.add(Entry(user_id=user.id, task_id=task_id, day=day, value=value))
            added += 1
    db.commit()
    return ImportOut(imported=added)
