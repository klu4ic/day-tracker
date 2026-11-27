from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Task, User
from .security import hash_password

MIN_PASSWORD = 8

def _task(key, name, hint, kind, target, color, icon, optional=False) -> dict:
    return {"key": key, "name": name, "hint": hint, "kind": kind, "target": target,
            "color": color, "icon": icon, "optional": optional}


DEFAULT_TASKS: list[dict] = [
    _task("new", "Нові товари", "знайти", "count", 2, "#ff2bd6", "plus"),
    _task("anal", "Аналіз товарів", "розібрати по цифрах", "count", 2, "#29e7ff", "scan"),
    _task("order", "Замовити товари", "у постачальника", "count", 2, "#a35cff", "cart"),
    _task("add", "Додати товари", "в каталог", "count", 2, "#ff4f8b", "up"),
    _task("dev", "Розробка", "година", "timer", 3600, "#ffa63d", "code", optional=True),
    _task("call1", "Обдзвін незаборів", "хто не забрав", "check", 1, "#3df0c2", "phone"),
    _task("call2", "Обдзвін заявок", "кому не відписали", "check", 1, "#5b8cff", "msg"),
]


class ServiceError(ValueError):
    pass


def normalize_username(username: str) -> str:
    return username.strip().lower()


def create_user(db: Session, username: str, password: str) -> User:
    username = normalize_username(username)
    if not username:
        raise ServiceError("Порожній логін")
    if len(password) < MIN_PASSWORD:
        raise ServiceError(f"Пароль має бути не коротше {MIN_PASSWORD} символів")
    if db.scalar(select(User).where(User.username == username)):
        raise ServiceError(f"Користувач {username} вже існує")

    user = User(username=username, password_hash=hash_password(password))
    user.tasks = [Task(position=i, **t) for i, t in enumerate(DEFAULT_TASKS)]
    db.add(user)
    db.commit()
    return user


def set_password(db: Session, username: str, password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ServiceError(f"Пароль має бути не коротше {MIN_PASSWORD} символів")
    user = db.scalar(select(User).where(User.username == normalize_username(username)))
    if user is None:
        raise ServiceError("Користувача не знайдено")
    user.password_hash = hash_password(password)
    db.commit()
