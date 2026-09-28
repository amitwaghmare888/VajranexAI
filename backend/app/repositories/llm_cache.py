"""Response cache rows (`llm_cache`): one JSON value per input hash."""

from typing import Any

from sqlmodel import Session

from app.repositories.models import LlmCacheEntry, utcnow


class LlmCacheRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, key: str) -> LlmCacheEntry | None:
        """Return the entry stored under `key`, or None."""
        return self._session.get(LlmCacheEntry, key)

    def put(self, key: str, namespace: str, value: dict[str, Any]) -> LlmCacheEntry:
        """Insert or replace the entry for `key` (last write wins) and flush."""
        entry = self._session.get(LlmCacheEntry, key)
        if entry is None:
            entry = LlmCacheEntry(key=key, namespace=namespace, value=value)
        else:
            entry.namespace = namespace
            entry.value = value
            entry.created_at = utcnow()  # a refreshed answer starts a new time-to-live
        self._session.add(entry)
        self._session.flush()
        return entry
