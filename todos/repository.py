import datetime
from typing import List, Optional

from sqlalchemy import func

import models


def for_day(db, owner_id: str, day: datetime.date) -> List[models.Todo]:
    """Open items first, then done ones, each in their own order."""
    return (
        db.query(models.Todo)
        .filter(models.Todo.owner_id == owner_id, models.Todo.day == day)
        .order_by(models.Todo.done_at.isnot(None), models.Todo.position, models.Todo.id)
        .all()
    )


def inbox(db, owner_id: str) -> List[models.Todo]:
    """Todos without a day, oldest first unless reordered. Done ones never stay here."""
    return (
        db.query(models.Todo)
        .filter(models.Todo.owner_id == owner_id, models.Todo.day.is_(None))
        .order_by(models.Todo.position, models.Todo.id)
        .all()
    )


def open_before(db, owner_id: str, day: datetime.date) -> List[models.Todo]:
    return (
        db.query(models.Todo)
        .filter(models.Todo.owner_id == owner_id, models.Todo.day < day, models.Todo.done_at.is_(None))
        .order_by(models.Todo.day, models.Todo.position, models.Todo.id)
        .all()
    )


def get(db, owner_id: str, todo_id: int) -> Optional[models.Todo]:
    return db.query(models.Todo).filter(models.Todo.owner_id == owner_id, models.Todo.id == todo_id).first()


def max_position(db, owner_id: str, day: Optional[datetime.date]) -> int:
    """Last position in a day's list, or in the Inbox when day is None."""
    value = (
        db.query(func.max(models.Todo.position))
        .filter(models.Todo.owner_id == owner_id,
                models.Todo.day.is_(None) if day is None else models.Todo.day == day)
        .scalar()
    )
    return int(value if value is not None else -1)



def tags(db, owner_id: str) -> List[str]:
    rows = (
        db.query(models.Todo.tag)
        .filter(models.Todo.owner_id == owner_id, models.Todo.tag.isnot(None))
        .distinct()
        .all()
    )
    return sorted((r[0] for r in rows), key=str.lower)
