"""In-memory sliding-window rate limiter.

State lives in this process only: fine for the single-worker demo deployment, but a multi-worker
or multi-host deployment would need a shared store (e.g. Redis). See docs/adr/0002.
"""

import math
import threading
from collections import deque

from app.core.clock import Clock, system_clock

# Above this many tracked keys, keys with no attempts inside the window are pruned.
_PRUNE_THRESHOLD = 10_000


class SlidingWindowRateLimiter:
    """Allows at most `limit` attempts per key within any `window_seconds` interval.

    Thread-safe: sync FastAPI endpoints run in a threadpool.
    """

    def __init__(self, *, limit: int, window_seconds: float, clock: Clock = system_clock) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._attempts: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> int | None:
        """Record one attempt for `key`.

        Returns:
            None when the attempt is allowed, otherwise the whole seconds to wait before the
            oldest attempt leaves the window. A rejected attempt is not recorded.
        """
        now = self._clock().timestamp()
        with self._lock:
            if len(self._attempts) > _PRUNE_THRESHOLD:
                self._prune(now)
            attempts = self._attempts.setdefault(key, deque())
            while attempts and attempts[0] <= now - self._window:
                attempts.popleft()
            if len(attempts) >= self._limit:
                return max(1, math.ceil(attempts[0] + self._window - now))
            attempts.append(now)
            return None

    def _prune(self, now: float) -> None:
        stale = [k for k, v in self._attempts.items() if not v or v[-1] <= now - self._window]
        for key in stale:
            del self._attempts[key]
