"""Daily progress: recording values, resetting a day, importing browser history,
and the progress/streak rules the page shows.

Rules are described in BUSINESS_RULES.md ("Прогрес дня" and "Серія").
"""
import datetime
from typing import Dict, Iterable, List, Mapping

from sqlalchemy.exc import IntegrityError

import models
from progress import repository
from tasks import repository as task_repository
from tasks.service import MAX_TARGET

MAX_VALUE = MAX_TARGET
FUTURE_SLACK_DAYS = 0
DEFAULT_RANGE_DAYS = 400
MAX_RANGE_DAYS = 800
MAX_IMPORT_DAYS = 2000
MAX_SECONDS_PER_DAY = 86_400


class ProgressError(ValueError):
    pass


class UnknownTask(ProgressError):
    pass


def _check_day(day: datetime.date, today: datetime.date) -> None:
    if day > today + datetime.timedelta(days=FUTURE_SLACK_DAYS):
        raise ProgressError("Не можна відмічати майбутні дні")


def _check_value(value) -> int:
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ProgressError("Значення має бути числом") from None
    if not 0 <= value <= MAX_VALUE:
        raise ProgressError(f"Значення має бути від 0 до {MAX_VALUE}")
    return value


def days_map(db, owner_id: str, start: datetime.date, end: datetime.date) -> Dict[str, Dict[str, int]]:
    """{'2026-11-27': {'new': 2, 'dev': 1800}} for days with any progress."""
    if start > end or (end - start).days > MAX_RANGE_DAYS:
        raise ProgressError("Некоректний діапазон дат")
    result: Dict[str, Dict[str, int]] = {}
    for day, key, value in repository.entries_between(db, owner_id, start, end):
        result.setdefault(day.isoformat(), {})[key] = int(value)
    return result


def _upsert(db, owner_id: str, day: datetime.date, task_key: str, field: str, amount: int) -> None:
    """Write one field of the (task, day) entry, leaving the other field as it is."""
    task = task_repository.by_key(db, owner_id, task_key)
    if task is None:
        raise UnknownTask("Задачу не знайдено")

    def write() -> None:
        entry = repository.get_entry(db, task.id, day)
        if entry is None:
            entry = models.DayEntry(owner_id=owner_id, task_id=task.id, day=day, value=0, seconds=0)
            db.add(entry)
        setattr(entry, field, amount)
        db.commit()

    try:
        write()
    except IntegrityError:  # a parallel request inserted the same (task, day) first
        db.rollback()
        write()


def set_value(db, owner_id: str, day: datetime.date, task_key: str, value, today: datetime.date) -> int:
    _check_day(day, today)
    value = _check_value(value)
    _upsert(db, owner_id, day, task_key, "value", value)
    return value


def set_seconds(db, owner_id: str, day: datetime.date, task_key: str, seconds, today: datetime.date) -> int:
    """Total time spent on a task that day (the page sends the running total, not a delta)."""
    _check_day(day, today)
    seconds = _check_value(seconds)
    if seconds > MAX_SECONDS_PER_DAY:
        raise ProgressError("За день не може бути більше 24 годин")
    _upsert(db, owner_id, day, task_key, "seconds", seconds)
    return seconds


def time_map(db, owner_id: str, start: datetime.date, end: datetime.date) -> Dict[str, Dict[str, int]]:
    """{'2026-11-27': {'new': 1250}} — tracked seconds for days that have any."""
    if start > end or (end - start).days > MAX_RANGE_DAYS:
        raise ProgressError("Некоректний діапазон дат")
    result: Dict[str, Dict[str, int]] = {}
    for day, key, seconds in repository.time_between(db, owner_id, start, end):
        result.setdefault(day.isoformat(), {})[key] = int(seconds)
    return result


def reset_day(db, owner_id: str, day: datetime.date) -> None:
    repository.delete_day(db, owner_id, day)
    db.commit()


def import_days(db, owner_id: str, days: Mapping[datetime.date, Mapping[str, int]],
                today: datetime.date) -> int:
    """One-time import of progress kept in the browser. Never overwrites server data;
    unknown task keys, future days and zero values are skipped."""
    if len(days) > MAX_IMPORT_DAYS:
        raise ProgressError(f"Не більше {MAX_IMPORT_DAYS} днів за раз")
    task_ids = task_repository.keys_to_ids(db, owner_id)
    existing = repository.existing_pairs(db, owner_id, days.keys())
    added = 0
    for day, values in days.items():
        if day > today:
            continue
        for key, raw in values.items():
            task_id = task_ids.get(key)
            if task_id is None or (task_id, day) in existing:
                continue
            try:
                value = _check_value(raw)
            except ProgressError:
                continue
            if value == 0:
                continue
            db.add(models.DayEntry(owner_id=owner_id, task_id=task_id, day=day, value=value, seconds=0))
            added += 1
    db.commit()
    return added


# ---- progress rules (pure; mirrored in static/js/tracker.js for instant feedback) ----

def day_progress(tasks: Iterable, values: Mapping[str, int]) -> float:
    """Average completion of required tasks, each capped at 100 %. Optional tasks never count."""
    required = [task for task in tasks if not task.optional]
    if not required:
        return 0.0
    total = sum(min(max(values.get(task.key, 0), 0) / task.target, 1.0) for task in required)
    return total / len(required)


def is_closed(tasks: Iterable, values: Mapping[str, int]) -> bool:
    return day_progress(tasks, values) >= 1.0


def current_streak(tasks: List, days: Mapping[str, Mapping[str, int]], today: datetime.date) -> int:
    """Closed days in a row ending today, or yesterday while today is still open."""
    day = today
    if not is_closed(tasks, days.get(day.isoformat(), {})):
        day -= datetime.timedelta(days=1)
    streak = 0
    while is_closed(tasks, days.get(day.isoformat(), {})):
        streak += 1
        day -= datetime.timedelta(days=1)
    return streak


def best_streak(tasks: List, days: Mapping[str, Mapping[str, int]]) -> int:
    best = run = 0
    previous = None
    for key in sorted(days):
        day = datetime.date.fromisoformat(key)
        if is_closed(tasks, days[key]):
            run = run + 1 if previous is not None and day - previous == datetime.timedelta(days=1) else 1
            best = max(best, run)
            previous = day
        else:
            run, previous = 0, None
    return best


def summary(tasks: List, days: Mapping[str, Mapping[str, int]], today: datetime.date) -> dict:
    return {
        "today_progress": round(day_progress(tasks, days.get(today.isoformat(), {})), 4),
        "streak": current_streak(tasks, days, today),
        "best_streak": best_streak(tasks, days),
    }
