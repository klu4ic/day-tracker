import datetime
from typing import Iterable, List, Optional, Set, Tuple

import models


def entries_between(db, owner_id: str, start: datetime.date, end: datetime.date) -> List[Tuple]:
    """(day, task_key, value) for non-zero entries in [start, end], archived tasks included."""
    return (
        db.query(models.DayEntry.day, models.Task.key, models.DayEntry.value)
        .join(models.Task, models.Task.id == models.DayEntry.task_id)
        .filter(
            models.DayEntry.owner_id == owner_id,
            models.DayEntry.day >= start,
            models.DayEntry.day <= end,
            models.DayEntry.value > 0,
        )
        .all()
    )


def time_between(db, owner_id: str, start: datetime.date, end: datetime.date) -> List[Tuple]:
    """(day, task_key, seconds) for entries with tracked time in [start, end]."""
    return (
        db.query(models.DayEntry.day, models.Task.key, models.DayEntry.seconds)
        .join(models.Task, models.Task.id == models.DayEntry.task_id)
        .filter(
            models.DayEntry.owner_id == owner_id,
            models.DayEntry.day >= start,
            models.DayEntry.day <= end,
            models.DayEntry.seconds > 0,
        )
        .all()
    )


def get_entry(db, task_id: int, day: datetime.date) -> Optional[models.DayEntry]:
    return db.query(models.DayEntry).filter(models.DayEntry.task_id == task_id,
                                            models.DayEntry.day == day).first()


def delete_day(db, owner_id: str, day: datetime.date) -> int:
    return (
        db.query(models.DayEntry)
        .filter(models.DayEntry.owner_id == owner_id, models.DayEntry.day == day)
        .delete(synchronize_session=False)
    )


def existing_pairs(db, owner_id: str, days: Iterable[datetime.date]) -> Set[Tuple[int, datetime.date]]:
    days = list(days)
    if not days:
        return set()
    rows = (
        db.query(models.DayEntry.task_id, models.DayEntry.day)
        .filter(models.DayEntry.owner_id == owner_id, models.DayEntry.day.in_(days))
        .all()
    )
    return {(task_id, day) for task_id, day in rows}
