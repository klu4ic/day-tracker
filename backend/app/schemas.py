from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TaskKind = Literal["count", "check", "timer"]
MAX_VALUE = 172_800  # 48 h in seconds; also caps counters


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    timezone: str


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    name: str
    hint: str
    kind: TaskKind
    target: int
    optional: bool
    color: str
    icon: str
    position: int


class TaskCreate(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_-]{1,32}$")
    name: str = Field(min_length=1, max_length=80)
    hint: str = Field(default="", max_length=120)
    kind: TaskKind
    target: int = Field(ge=1, le=MAX_VALUE)
    optional: bool = False
    color: str = Field(default="#ff2bd6", pattern=r"^#[0-9a-fA-F]{6}$")
    icon: str = Field(default="dot", pattern=r"^[a-z0-9_-]{1,24}$")

    @field_validator("target")
    @classmethod
    def _check_target(cls, v: int, info) -> int:
        if info.data.get("kind") == "check" and v != 1:
            raise ValueError("check tasks have target 1")
        return v


class TaskUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    hint: str | None = Field(default=None, max_length=120)
    target: int | None = Field(default=None, ge=1, le=MAX_VALUE)
    optional: bool | None = None
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    icon: str | None = Field(default=None, pattern=r"^[a-z0-9_-]{1,24}$")


class TaskOrder(BaseModel):
    ids: list[int] = Field(max_length=100)


class EntryIn(BaseModel):
    value: int = Field(ge=0, le=MAX_VALUE)


class EntryOut(BaseModel):
    day: date
    task_key: str
    value: int


class ImportIn(BaseModel):
    days: dict[date, dict[str, int]] = Field(max_length=2000)


class ImportOut(BaseModel):
    imported: int
