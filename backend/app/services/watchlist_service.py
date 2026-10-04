"""Watchlist use cases: list with matches and stats, add, change and remove entries (audited).

Entries are keyed like graph nodes (`<type>:<normalised value>`), so an identifier typed by an
investigator matches the same identifier extracted from evidence.
"""

import ipaddress
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from sqlmodel import Session

from app.core.clock import as_utc
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.normalize import canonical_url, normalize_email, normalize_phone, registered_domain
from app.kg.store import LINK_IDENTIFIER_TYPES, node_key
from app.repositories.audit_log import AuditLogRepository
from app.repositories.base import get_many_scoped
from app.repositories.models import User, WatchlistEntry, utcnow
from app.repositories.watchlist import WatchlistRepository
from app.services.auth_service import Principal
from app.tools.pii_mask import UPI_RE

WatchlistStatus = Literal["malicious", "suspicious"]
RECENT_MATCHES = 3
WEEK = timedelta(days=7)
# How an invalid value is named in the error ("Not a valid phone number: check the value").
_VALUE_NOUNS = {
    "Phone": "phone number",
    "Email": "email address",
    "URL": "URL",
    "Domain": "domain",
    "Account": "UPI ID or account number",
    "IP": "IP address",
}


def normalize_identifier(entity_type: str, raw: str) -> str | None:
    """The graph value of an identifier typed by a person, or None when it is not valid."""
    value = raw.strip()
    if entity_type == "Phone":
        return normalize_phone(value)
    if entity_type == "Email":
        return normalize_email(value)
    if entity_type == "URL":
        return canonical_url(value)
    if entity_type == "Domain":
        return registered_domain(value)
    if entity_type == "Account":
        lowered = value.lower()
        return lowered if UPI_RE.fullmatch(lowered) or value.isdigit() else None
    if entity_type == "IP":
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            return None
    return None


@dataclass(frozen=True, slots=True)
class RecentMatch:
    case_id: str
    reference: str
    title: str
    risk_level: str | None
    matched_at: datetime


@dataclass(frozen=True, slots=True)
class WatchlistItem:
    entry: WatchlistEntry
    added_by: str | None
    match_count: int
    last_match_at: datetime | None
    recent_matches: list[RecentMatch]


@dataclass(frozen=True, slots=True)
class WatchlistView:
    items: list[WatchlistItem]
    matches_this_week: int
    cases_flagged: int


class WatchlistService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._entries = WatchlistRepository(session)
        self._audit = AuditLogRepository(session)

    def overview(
        self,
        workspace_id: str,
        *,
        entity_type: str | None = None,
        status: str | None = None,
        query: str | None = None,
    ) -> WatchlistView:
        """Entries (newest first, optionally filtered) with their matches, and the stats: matches
        in the last 7 days and cases with any match."""
        matches = self._entries.matches(workspace_id)
        per_entry: dict[str, list[RecentMatch]] = {}
        for match, case in matches:
            per_entry.setdefault(match.entry_id, []).append(
                RecentMatch(
                    case.id, case.reference, case.title, case.risk_level, as_utc(match.created_at)
                )
            )
        needle = (query or "").strip().lower()
        entries = [
            e
            for e in self._entries.list(workspace_id)
            if (entity_type is None or e.entity_type == entity_type)
            and (status is None or e.status == status)
            and (not needle or needle in f"{e.value} {e.note}".lower())
        ]
        authors = [e.created_by for e in entries if e.created_by]
        users = get_many_scoped(self._session, User, workspace_id, authors)
        since = utcnow() - WEEK
        return WatchlistView(
            items=[self._item(e, per_entry.get(e.id, []), users) for e in entries],
            matches_this_week=sum(1 for m, _ in matches if as_utc(m.created_at) >= since),
            cases_flagged=len({m.case_id for m, _ in matches}),
        )

    def create(
        self,
        principal: Principal,
        *,
        entity_type: str,
        value: str,
        status: WatchlistStatus,
        note: str,
        ip: str | None,
    ) -> WatchlistItem:
        """Add an identifier (audited).

        Raises:
            ValidationFailed: unknown type or an invalid value for it.
            Conflict: the identifier is already on the watchlist.
        """
        if entity_type not in LINK_IDENTIFIER_TYPES:
            raise ValidationFailed(f"Unsupported identifier type: {entity_type}")
        normalized = normalize_identifier(entity_type, value)
        if normalized is None:
            noun = _VALUE_NOUNS.get(entity_type, entity_type)
            raise ValidationFailed(f"Not a valid {noun}: check the value")
        key = node_key(entity_type, normalized)
        if self._entries.by_keys(principal.workspace_id, [key]):
            raise Conflict("This identifier is already on the watchlist")
        entry = self._entries.create(
            workspace_id=principal.workspace_id,
            entity_key=key,
            entity_type=entity_type,
            value=normalized,
            status=status,
            note=note.strip(),
            created_by=principal.user_id,
        )
        self._record("create", entry, principal, ip, {"status": status})
        self._session.commit()
        users = get_many_scoped(self._session, User, principal.workspace_id, [principal.user_id])
        return self._item(entry, [], users)

    def update(
        self,
        principal: Principal,
        entry_id: str,
        *,
        status: WatchlistStatus | None,
        note: str | None,
        ip: str | None,
    ) -> WatchlistEntry:
        """Change an entry's status or note (audited). Raises `NotFound`."""
        entry = self._require(principal.workspace_id, entry_id)
        self._entries.update(entry, status=status, note=None if note is None else note.strip())
        self._record("update", entry, principal, ip, {"status": entry.status})
        self._session.commit()
        return entry

    def delete(self, principal: Principal, entry_id: str, ip: str | None) -> None:
        """Remove an entry and its matches (audited). Raises `NotFound`."""
        entry = self._require(principal.workspace_id, entry_id)
        self._record("delete", entry, principal, ip, {})
        self._entries.delete(entry)
        self._session.commit()

    def _require(self, workspace_id: str, entry_id: str) -> WatchlistEntry:
        entry = self._entries.get(workspace_id, entry_id)
        if entry is None:
            raise NotFound("Watchlist entry not found")
        return entry

    def _item(
        self, entry: WatchlistEntry, matches: list[RecentMatch], users: dict[str, User]
    ) -> WatchlistItem:
        latest_per_case: dict[str, RecentMatch] = {}
        for match in matches:  # newest first
            latest_per_case.setdefault(match.case_id, match)
        author = users.get(entry.created_by or "")
        return WatchlistItem(
            entry=entry,
            added_by=author.name if author else None,
            match_count=len(matches),
            last_match_at=matches[0].matched_at if matches else None,
            recent_matches=list(latest_per_case.values())[:RECENT_MATCHES],
        )

    def _record(
        self,
        action: Literal["create", "update", "delete"],
        entry: WatchlistEntry,
        principal: Principal,
        ip: str | None,
        detail: dict[str, str],
    ) -> None:
        # The key and status, never the note: notes are free text.
        self._audit.record(
            action=action,
            target_type="watchlist_entry",
            target_id=entry.id,
            workspace_id=principal.workspace_id,
            actor_user_id=principal.user_id,
            ip=ip,
            detail={"entity_key": entry.entity_key, **detail},
        )
