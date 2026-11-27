"""Daily task definitions: defaults, validation and lifecycle.

Rules are described in BUSINESS_RULES.md ("Задачі").
"""
import datetime
import re
from typing import List, Optional

import models
from tasks import repository

KINDS = ("count", "check", "timer")
MAX_TARGET = 172_800  # 48 h in seconds; also caps counters
KEY_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ICON_RE = re.compile(r"^[a-z0-9_-]{1,24}$")


class TaskError(ValueError):
    pass


class TaskConflict(TaskError):
    pass


class TaskNotFound(TaskError):
    pass


def _default(key, name, hint, kind, target, color, icon, optional=False) -> dict:
    return {"key": key, "name": name, "hint": hint, "kind": kind, "target": target,
            "color": color, "icon": icon, "optional": optional}


DEFAULT_TASKS = (
    _default("new", "Нові товари", "знайти", "count", 2, "#ff2bd6", "plus"),
    _default("anal", "Аналіз товарів", "розібрати по цифрах", "count", 2, "#29e7ff", "scan"),
    _default("order", "Замовити товари", "у постачальника", "count", 2, "#a35cff", "cart"),
    _default("add", "Додати товари", "в каталог", "count", 2, "#ff4f8b", "up"),
    _default("dev", "Розробка", "година", "timer", 3600, "#ffa63d", "code", optional=True),
    _default("call1", "Обдзвін незаборів", "хто не забрав", "check", 1, "#3df0c2", "phone"),
    _default("call2", "Обдзвін заявок", "кому не відписали", "check", 1, "#5b8cff", "msg"),
)


def _clean_text(value, field: str, max_length: int, required: bool) -> str:
    text = str(value or "").strip()
    if required and not text:
        raise TaskError(f"Поле {field} обовʼязкове")
    if len(text) > max_length:
        raise TaskError(f"Поле {field} довше за {max_length} символів")
    return text


def _validate_target(kind: str, target) -> int:
    try:
        target = int(target)
    except (TypeError, ValueError):
        raise TaskError("Ціль має бути числом") from None
    if not 1 <= target <= MAX_TARGET:
        raise TaskError(f"Ціль має бути від 1 до {MAX_TARGET}")
    if kind == "check" and target != 1:
        raise TaskError("У задачі-галочки ціль завжди 1")
    return target


def _validate_style(color: Optional[str], icon: Optional[str]) -> None:
    if color is not None and not COLOR_RE.match(color):
        raise TaskError("Колір має бути у форматі #rrggbb")
    if icon is not None and not ICON_RE.match(icon):
        raise TaskError("Некоректна назва іконки")


def ensure_defaults(db, owner_id: str) -> None:
    """A new user starts with the standard daily plan. Runs once per user."""
    if repository.has_any(db, owner_id):
        return
    for position, task in enumerate(DEFAULT_TASKS):
        db.add(models.Task(owner_id=owner_id, position=position, **task))
    db.commit()


def list_tasks(db, owner_id: str) -> List[models.Task]:
    ensure_defaults(db, owner_id)
    return repository.active(db, owner_id)


def _free_key(db, owner_id: str) -> str:
    n = 1
    while repository.by_key(db, owner_id, f"c{n}") is not None:
        n += 1
    return f"c{n}"


def create_task(db, owner_id: str, *, name: str, kind: str, target, key: Optional[str] = None, hint: str = "",
                optional: bool = False, color: str = "#ff2bd6", icon: str = "dot") -> models.Task:
    """`key` is generated (c1, c2, ...) when not given, so the UI only asks for a name."""
    key = key or _free_key(db, owner_id)
    if not KEY_RE.match(key):
        raise TaskError("Ключ: лише a-z, 0-9, _ і -, до 32 символів")
    if kind not in KINDS:
        raise TaskError("Тип задачі: count, check або timer")
    target = _validate_target(kind, target)
    _validate_style(color, icon)
    if repository.by_key(db, owner_id, key) is not None:
        raise TaskConflict("Задача з таким ключем вже є")
    task = models.Task(
        owner_id=owner_id, key=key, kind=kind, target=target,
        name=_clean_text(name, "назва", 80, required=True),
        hint=_clean_text(hint, "підказка", 120, required=False),
        optional=bool(optional), color=color, icon=icon,
        position=repository.max_position(db, owner_id) + 1,
    )
    db.add(task)
    db.commit()
    return task


def update_task(db, owner_id: str, task_id: int, changes: dict) -> models.Task:
    """Key and kind are immutable: stored progress is interpreted through them."""
    task = repository.get_active(db, owner_id, task_id)
    if task is None:
        raise TaskNotFound("Задачу не знайдено")
    if "name" in changes:
        task.name = _clean_text(changes["name"], "назва", 80, required=True)
    if "hint" in changes:
        task.hint = _clean_text(changes["hint"], "підказка", 120, required=False)
    if "target" in changes:
        task.target = _validate_target(task.kind, changes["target"])
    if "optional" in changes:
        task.optional = bool(changes["optional"])
    _validate_style(changes.get("color"), changes.get("icon"))
    if "color" in changes:
        task.color = changes["color"]
    if "icon" in changes:
        task.icon = changes["icon"]
    db.commit()
    return task


def archive_task(db, owner_id: str, task_id: int, now: datetime.datetime) -> None:
    task = repository.get_active(db, owner_id, task_id)
    if task is None:
        raise TaskNotFound("Задачу не знайдено")
    task.archived_at = now
    db.commit()


def reorder(db, owner_id: str, ids: List[int]) -> List[models.Task]:
    tasks = {task.id: task for task in repository.active(db, owner_id)}
    for position, task_id in enumerate(ids):
        if task_id in tasks:
            tasks[task_id].position = position
    db.commit()
    return repository.active(db, owner_id)
