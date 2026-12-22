"""A context-local logical clock for repeatable retention and expiry checks."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

_instant: ContextVar[datetime | None] = ContextVar("logical_time", default=None)


def now() -> datetime:
    return _instant.get() or datetime.now(UTC)


@contextmanager
def at(instant: datetime) -> Iterator[None]:
    if instant.utcoffset() is None:
        raise ValueError("Logical time must include a UTC offset")
    token = _instant.set(instant.astimezone(UTC))
    try:
        yield
    finally:
        _instant.reset(token)
