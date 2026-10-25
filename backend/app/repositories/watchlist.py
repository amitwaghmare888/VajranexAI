"""Watchlist entries and their matches in investigated cases."""

from collections.abc import Iterable, Sequence
from datetime import datetime

from sqlmodel import Session, col, func, select

from app.repositories.base import get_scoped
from app.repositories.models import Case, WatchlistEntry, WatchlistMatch, utcnow


class WatchlistRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        workspace_id: str,
        entity_key: str,
        entity_type: str,
        value: str,
        status: str,
        note: str,
        created_by: str | None,
    ) -> WatchlistEntry:
        entry = WatchlistEntry(
            workspace_id=workspace_id,
            entity_key=entity_key,
            entity_type=entity_type,
            value=value,
            status=status,
            note=note,
            created_by=created_by,
        )
        self._session.add(entry)
        self._session.flush()
        return entry

    def get(self, workspace_id: str, entry_id: str) -> WatchlistEntry | None:
        return get_scoped(self._session, WatchlistEntry, workspace_id, entry_id)

    def by_keys(self, workspace_id: str, keys: Iterable[str]) -> dict[str, WatchlistEntry]:
        """Entries for these entity keys, by key."""
        wanted = set(keys)
        if not wanted:
            return {}
        query = select(WatchlistEntry).where(
            WatchlistEntry.workspace_id == workspace_id,
            col(WatchlistEntry.entity_key).in_(wanted),
        )
        return {entry.entity_key: entry for entry in self._session.exec(query)}

    def list(self, workspace_id: str) -> Sequence[WatchlistEntry]:
        """Every entry of the workspace, newest first."""
        query = (
            select(WatchlistEntry)
            .where(WatchlistEntry.workspace_id == workspace_id)
            .order_by(col(WatchlistEntry.created_at).desc(), col(WatchlistEntry.id))
        )
        return list(self._session.exec(query))

    def update(self, entry: WatchlistEntry, *, status: str | None, note: str | None) -> None:
        if status is not None:
            entry.status = status
        if note is not None:
            entry.note = note
        entry.updated_at = utcnow()
        self._session.add(entry)
        self._session.flush()

    def delete(self, entry: WatchlistEntry) -> None:
        self._session.delete(entry)
        self._session.flush()

    def case_has_match(self, entry_id: str, case_id: str) -> bool:
        """True when an earlier run of the case already matched the entry."""
        query = select(WatchlistMatch.id).where(
            WatchlistMatch.entry_id == entry_id, WatchlistMatch.case_id == case_id
        )
        return self._session.exec(query).first() is not None

    def add_match(
        self, workspace_id: str, entry_id: str, case_id: str, run_id: str
    ) -> WatchlistMatch | None:
        """Record a match of one run; None when this run already recorded it."""
        exists = self._session.exec(
            select(WatchlistMatch.id).where(
                WatchlistMatch.entry_id == entry_id, WatchlistMatch.investigation_run_id == run_id
            )
        ).first()
        if exists is not None:
            return None
        match = WatchlistMatch(
            workspace_id=workspace_id,
            entry_id=entry_id,
            case_id=case_id,
            investigation_run_id=run_id,
        )
        self._session.add(match)
        self._session.flush()
        return match

    def matches(self, workspace_id: str) -> Sequence[tuple[WatchlistMatch, Case]]:
        """Every match of the workspace with its case, newest first."""
        query = (
            select(WatchlistMatch, Case)
            .join(Case, col(Case.id) == col(WatchlistMatch.case_id))
            .where(WatchlistMatch.workspace_id == workspace_id)
            .order_by(col(WatchlistMatch.created_at).desc())
        )
        return list(self._session.exec(query).all())

    def entries_matched_by_run(self, workspace_id: str, run_id: str) -> Sequence[WatchlistEntry]:
        """The entries one investigation run matched, in key order."""
        query = (
            select(WatchlistEntry)
            .join(WatchlistMatch, col(WatchlistMatch.entry_id) == col(WatchlistEntry.id))
            .where(
                WatchlistMatch.workspace_id == workspace_id,
                WatchlistMatch.investigation_run_id == run_id,
            )
            .order_by(col(WatchlistEntry.entity_key))
        )
        return list(self._session.exec(query).all())

    def match_count_since(self, workspace_id: str, since: datetime) -> int:
        query = select(func.count()).where(
            WatchlistMatch.workspace_id == workspace_id, WatchlistMatch.created_at >= since
        )
        return int(self._session.exec(query).one())
