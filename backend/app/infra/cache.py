"""SQLite-backed response cache for external calls (LLM gateway, decision models).

Free-tier quota is the scarcest resource, so every external answer is stored under the SHA-256
of its input and reused (see the free-tier-llm skill). Callers pass PII-masked input and store
masked output; the cache never needs to hold identifiers.

The cache is an optimisation: a read or write failure is logged and treated as a miss, never
raised, so a locked or broken database cannot break the pipeline.
"""

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.core.clock import as_utc
from app.repositories.llm_cache import LlmCacheRepository

logger = structlog.get_logger(__name__)

_SEPARATOR = "\x1f"  # ASCII unit separator: cannot be confused with text inside a part


def cache_key(namespace: str, *parts: str) -> str:
    """SHA-256 hex digest of the namespace and the ordered key parts.

    Parts are joined with a separator, so ("ab", "c") and ("a", "bc") give different keys.
    """
    payload = _SEPARATOR.join((namespace, *parts)).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class ResponseCache:
    """Get and put JSON objects by key; each call runs in its own short transaction."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def get(self, key: str, max_age: timedelta | None = None) -> dict[str, Any] | None:
        """Return the cached value for `key`, or None on a miss, an entry older than `max_age`
        or a database error."""
        try:
            with Session(self._engine) as session:
                entry = LlmCacheRepository(session).get(key)
                if entry is None:
                    return None
                if max_age is not None and datetime.now(UTC) - as_utc(entry.created_at) > max_age:
                    return None
                return dict(entry.value)
        except SQLAlchemyError as exc:
            logger.warning("cache_read_failed", error=type(exc).__name__)
            return None

    def put(self, key: str, namespace: str, value: dict[str, Any]) -> None:
        """Store `value` under `key`. Failures are logged and ignored."""
        try:
            with Session(self._engine) as session:
                LlmCacheRepository(session).put(key, namespace, value)
                session.commit()
        except SQLAlchemyError as exc:
            logger.warning("cache_write_failed", namespace=namespace, error=type(exc).__name__)
