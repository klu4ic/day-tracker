from typing import List, Optional

from sqlalchemy import func

import models


def active(db, owner_id: str) -> List[models.Task]:
    return (
        db.query(models.Task)
        .filter(models.Task.owner_id == owner_id, models.Task.archived_at.is_(None))
        .order_by(models.Task.position, models.Task.id)
        .all()
    )


def get_active(db, owner_id: str, task_id: int) -> Optional[models.Task]:
    return (
        db.query(models.Task)
        .filter(models.Task.owner_id == owner_id, models.Task.id == task_id,
                models.Task.archived_at.is_(None))
        .first()
    )


def by_key(db, owner_id: str, key: str) -> Optional[models.Task]:
    """Archived tasks included: their keys stay reserved and their history readable."""
    return db.query(models.Task).filter(models.Task.owner_id == owner_id, models.Task.key == key).first()


def keys_to_ids(db, owner_id: str) -> dict:
    return dict(db.query(models.Task.key, models.Task.id).filter(models.Task.owner_id == owner_id).all())


def has_any(db, owner_id: str) -> bool:
    return db.query(models.Task.id).filter(models.Task.owner_id == owner_id).first() is not None


def max_position(db, owner_id: str) -> int:
    value = db.query(func.max(models.Task.position)).filter(models.Task.owner_id == owner_id).scalar()
    return int(value or 0)
