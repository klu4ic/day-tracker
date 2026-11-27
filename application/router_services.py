from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class DashboardServices:
    templates: Any


@dataclass(frozen=True)
class ProgressServices:
    # `now_local()` is Kyiv wall-clock time; "today" for progress rules comes from it.
    now_local: Callable


@dataclass(frozen=True)
class TodosServices:
    # `now_local()` is Kyiv wall-clock time; carry-over and "tomorrow" are relative to it.
    now_local: Callable
