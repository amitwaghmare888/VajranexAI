"""Wall-clock access behind a callable, so tests can move time instead of sleeping."""

from collections.abc import Callable
from datetime import UTC, datetime

Clock = Callable[[], datetime]


def system_clock() -> datetime:
    """Current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """Treat a naive datetime as UTC.

    SQLite does not store time zones, so timestamps read back from it are naive even though
    they were written as UTC.
    """
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
