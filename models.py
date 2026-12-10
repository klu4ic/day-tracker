import datetime

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint

from database import Base


def utcnow() -> datetime.datetime:
    return datetime.datetime.utcnow()


class Task(Base):
    """A daily task of one user. Archived instead of deleted, so history stays intact."""

    __tablename__ = "tasks"
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_tasks_owner_key"),)

    id = Column(Integer, primary_key=True)
    owner_id = Column(String(64), nullable=False, index=True)  # Supabase user id
    key = Column(String(32), nullable=False)
    name = Column(String(80), nullable=False)
    hint = Column(String(120), nullable=False, default="")
    kind = Column(String(16), nullable=False)  # count | check | timer
    target = Column(Integer, nullable=False)  # pieces; 1 for check; seconds for timer
    optional = Column(Boolean, nullable=False, default=False)
    color = Column(String(7), nullable=False, default="#ff2bd6")
    icon = Column(String(24), nullable=False, default="dot")
    position = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    archived_at = Column(DateTime, nullable=True)


class DayEntry(Base):
    """Progress of one task on one day."""

    __tablename__ = "day_entries"
    __table_args__ = (
        UniqueConstraint("task_id", "day", name="uq_day_entries_task_day"),
        Index("ix_day_entries_owner_day", "owner_id", "day"),
    )

    id = Column(Integer, primary_key=True)
    owner_id = Column(String(64), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    day = Column(Date, nullable=False)
    value = Column(Integer, nullable=False, default=0)
    # Time spent on the task that day, tracked with its play button. Timer tasks keep time in `value`.
    seconds = Column(Integer, nullable=False, default=0, server_default="0")
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Todo(Base):
    """A one-off task planned for a day, or waiting in the Inbox (no day). Unfinished ones move forward."""

    __tablename__ = "todos"
    __table_args__ = (Index("ix_todos_owner_day", "owner_id", "day"),)

    id = Column(Integer, primary_key=True)
    owner_id = Column(String(64), nullable=False)
    title = Column(String(200), nullable=False)
    category = Column(String(16), nullable=False, default="personal", server_default="personal")  # work | personal
    day = Column(Date, nullable=True)  # the day it is currently planned for; NULL = in the Inbox
    original_day = Column(Date, nullable=True)  # the day it was first planned for; NULL until scheduled
    carry_count = Column(Integer, nullable=False, default=0)
    position = Column(Integer, nullable=False, default=0)
    energy = Column(Integer, nullable=True)  # 1 low, 2 medium, 3 above medium, 4 high
    minutes = Column(Integer, nullable=True)  # estimated time to do it
    tag = Column(String(32), nullable=True)
    done_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
