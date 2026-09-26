"""Sliding-window rate limiter."""

from datetime import UTC, datetime, timedelta

from app.infra.rate_limit import SlidingWindowRateLimiter


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def test_allows_limit_then_blocks_until_the_oldest_attempt_leaves_the_window() -> None:
    clock = _Clock()
    limiter = SlidingWindowRateLimiter(limit=5, window_seconds=60, clock=clock)

    assert [limiter.hit("k") for _ in range(5)] == [None] * 5
    assert limiter.hit("k") == 60

    clock.now += timedelta(seconds=30)
    assert limiter.hit("k") == 30

    clock.now += timedelta(seconds=30)
    assert limiter.hit("k") is None


def test_keys_are_independent() -> None:
    limiter = SlidingWindowRateLimiter(limit=1, window_seconds=60, clock=_Clock())

    assert limiter.hit("a") is None
    assert limiter.hit("a") is not None
    assert limiter.hit("b") is None
