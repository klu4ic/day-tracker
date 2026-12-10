"""One-off todos: add, finish, postpone, and automatic carry-over of unfinished ones.

Rules are described in BUSINESS_RULES.md ("Разові справи").
"""
import datetime
from typing import List, Optional

import models
from todos import repository

MAX_TITLE = 200
MAX_DAYS_AHEAD = 366
CATEGORIES = ("work", "personal")
DEFAULT_CATEGORY = "personal"
ENERGY_LEVELS = (1, 2, 3, 4)  # low, medium, above medium, high
MAX_MINUTES = 8 * 60
MAX_TAG = 32


class TodoError(ValueError):
    pass


class TodoNotFound(TodoError):
    pass


def _clean_title(title) -> str:
    text = " ".join(str(title or "").split())
    if not text:
        raise TodoError("Опиши справу")
    if len(text) > MAX_TITLE:
        raise TodoError(f"Не довше {MAX_TITLE} символів")
    return text


def _clean_category(category) -> str:
    value = str(category or DEFAULT_CATEGORY).strip().lower()
    if value not in CATEGORIES:
        raise TodoError("Невідома категорія справи")
    return value


def _clean_energy(energy) -> Optional[int]:
    """0 clears the level."""
    value = int(energy)
    if value == 0:
        return None
    if value not in ENERGY_LEVELS:
        raise TodoError("Рівень енергії: від 1 до 4")
    return value


def _clean_minutes(minutes) -> Optional[int]:
    """0 clears the estimate. Estimates go in 5-minute steps."""
    value = int(minutes)
    if value == 0:
        return None
    if value < 0 or value > MAX_MINUTES or value % 5:
        raise TodoError(f"Час: кратний 5 хв, до {MAX_MINUTES // 60} год")
    return value


def _clean_tag(tag) -> Optional[str]:
    """Empty clears the tag. A leading # is dropped, inner spaces collapse."""
    text = " ".join(str(tag or "").split()).lstrip("#").strip()
    if not text:
        return None
    if len(text) > MAX_TAG:
        raise TodoError(f"Тег не довше {MAX_TAG} символів")
    return text


def _apply_details(todo: models.Todo, energy=None, minutes=None, tag=None) -> None:
    if energy is not None:
        todo.energy = _clean_energy(energy)
    if minutes is not None:
        todo.minutes = _clean_minutes(minutes)
    if tag is not None:
        todo.tag = _clean_tag(tag)


def _check_planned_day(day: datetime.date, today: datetime.date) -> None:
    if day < today:
        raise TodoError("Справу можна планувати на сьогодні або пізніше")
    if day > today + datetime.timedelta(days=MAX_DAYS_AHEAD):
        raise TodoError("Задалеко наперед")


def _get(db, owner_id: str, todo_id: int) -> models.Todo:
    todo = repository.get(db, owner_id, todo_id)
    if todo is None:
        raise TodoNotFound("Справу не знайдено")
    return todo


def carry_over(db, owner_id: str, today: datetime.date) -> int:
    """Unfinished todos from earlier days move to today, appended after today's own items."""
    stale = repository.open_before(db, owner_id, today)
    if not stale:
        return 0
    position = repository.max_position(db, owner_id, today)
    for todo in stale:
        position += 1
        todo.day = today
        todo.position = position
        todo.carry_count = (todo.carry_count or 0) + 1
    db.commit()
    return len(stale)


def list_for_day(db, owner_id: str, day: datetime.date, today: datetime.date) -> List[models.Todo]:
    if day >= today:
        carry_over(db, owner_id, today)
    return repository.for_day(db, owner_id, day)


def list_tags(db, owner_id: str) -> List[str]:
    """Tags already in use, for suggestions."""
    return repository.tags(db, owner_id)


def list_inbox(db, owner_id: str) -> List[models.Todo]:
    return repository.inbox(db, owner_id)


def add(db, owner_id: str, title, day: Optional[datetime.date], today: datetime.date,
        category: Optional[str] = None, energy: Optional[int] = None, minutes: Optional[int] = None,
        tag: Optional[str] = None) -> models.Todo:
    """day=None puts the todo into the Inbox, to be given a day later."""
    if day is not None:
        _check_planned_day(day, today)
    todo = models.Todo(
        owner_id=owner_id,
        title=_clean_title(title),
        category=_clean_category(category),
        day=day,
        original_day=day,
        carry_count=0,
        position=repository.max_position(db, owner_id, day) + 1,
    )
    _apply_details(todo, energy, minutes, tag)
    db.add(todo)
    db.commit()
    return todo


def update(db, owner_id: str, todo_id: int, now: datetime.datetime,
           title: Optional[str] = None, done: Optional[bool] = None,
           category: Optional[str] = None, energy: Optional[int] = None,
           minutes: Optional[int] = None, tag: Optional[str] = None) -> models.Todo:
    """None leaves a field as it is; energy=0, minutes=0 or tag="" clear it."""
    todo = _get(db, owner_id, todo_id)
    _apply_details(todo, energy, minutes, tag)
    if title is not None:
        todo.title = _clean_title(title)
    if category is not None:
        todo.category = _clean_category(category)
    if done is not None:
        todo.done_at = (todo.done_at or now) if done else None
        if done and todo.day is None:
            # Finished straight from the Inbox: it counts as done today.
            _place_on(db, todo, now.date())
    db.commit()
    return todo


def postpone(db, owner_id: str, todo_id: int, today: datetime.date) -> models.Todo:
    """Move to the day after its current one (never into the past). Done todos stay put."""
    todo = _get(db, owner_id, todo_id)
    if todo.done_at is not None:
        raise TodoError("Виконану справу не переносять")
    if todo.day is None:
        raise TodoError("Справа в Inbox: спершу признач їй день")
    target = max(todo.day, today) + datetime.timedelta(days=1)
    _check_planned_day(target, today)
    todo.day = target
    todo.carry_count = (todo.carry_count or 0) + 1
    todo.position = repository.max_position(db, owner_id, target) + 1
    db.commit()
    return todo


def _place_on(db, todo: models.Todo, day: Optional[datetime.date]) -> None:
    todo.position = repository.max_position(db, todo.owner_id, day) + 1
    todo.day = day
    if day is not None and todo.original_day is None:
        todo.original_day = day


def schedule(db, owner_id: str, todo_id: int, day: Optional[datetime.date],
             today: datetime.date) -> models.Todo:
    """Give an open todo a day (today or later), or send it back to the Inbox with day=None.

    Choosing a day by hand is not a carry-over, so the carry counter stays as it was.
    """
    todo = _get(db, owner_id, todo_id)
    if todo.done_at is not None:
        raise TodoError("Виконану справу не переносять")
    if day is not None:
        _check_planned_day(day, today)
    if todo.day != day:
        _place_on(db, todo, day)
    db.commit()
    return todo


def delete(db, owner_id: str, todo_id: int) -> None:
    db.delete(_get(db, owner_id, todo_id))
    db.commit()


def reorder(db, owner_id: str, day: Optional[datetime.date], ids: List[int]) -> List[models.Todo]:
    """Reorder a day's list, or the Inbox when day is None."""
    load = (lambda: repository.inbox(db, owner_id)) if day is None else (lambda: repository.for_day(db, owner_id, day))
    items = {todo.id: todo for todo in load()}
    for position, todo_id in enumerate(ids):
        if todo_id in items:
            items[todo_id].position = position
    db.commit()
    return load()
