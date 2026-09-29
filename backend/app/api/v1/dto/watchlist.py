"""Request and response bodies of `/api/v1/watchlist` and `/api/v1/notifications`."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.dto.common import UtcDatetime
from app.core.normalize import safe_label
from app.repositories.models import WATCHLIST_NOTE_MAX_LENGTH, WatchlistEntry
from app.services.watchlist_service import WatchlistItem

IdentifierType = Literal["Phone", "Email", "URL", "Domain", "Account", "IP"]
WatchlistStatusIn = Literal["malicious", "suspicious"]
MAX_VALUE_LENGTH = 512


class WatchlistCreateIn(BaseModel):
    type: IdentifierType
    # As written; normalised like extracted identifiers (E.164 phones, canonical URLs, ...).
    value: str = Field(min_length=1, max_length=MAX_VALUE_LENGTH)
    status: WatchlistStatusIn
    note: str = Field(default="", max_length=WATCHLIST_NOTE_MAX_LENGTH)


class WatchlistUpdateIn(BaseModel):
    status: WatchlistStatusIn | None = None
    note: str | None = Field(default=None, max_length=WATCHLIST_NOTE_MAX_LENGTH)


class RecentMatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_id: str
    reference: str
    title: str
    risk_level: str | None
    matched_at: UtcDatetime


class WatchlistEntryOut(BaseModel):
    id: str
    entity_key: str
    entity_type: str
    value: str
    # Phones masked, links and domains defanged.
    label: str
    status: str
    note: str
    created_at: UtcDatetime
    updated_at: UtcDatetime

    @classmethod
    def of(cls, entry: WatchlistEntry) -> "WatchlistEntryOut":
        return cls(
            id=entry.id,
            entity_key=entry.entity_key,
            entity_type=entry.entity_type,
            value=entry.value,
            label=safe_label(entry.entity_type, entry.value),
            status=entry.status,
            note=entry.note,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
        )


class WatchlistItemOut(WatchlistEntryOut):
    added_by: str | None
    match_count: int
    last_match_at: UtcDatetime | None
    # The latest match per case, newest first (at most 3).
    recent_matches: list[RecentMatchOut]

    @classmethod
    def of_item(cls, item: WatchlistItem) -> "WatchlistItemOut":
        return cls(
            **WatchlistEntryOut.of(item.entry).model_dump(),
            added_by=item.added_by,
            match_count=item.match_count,
            last_match_at=item.last_match_at,
            recent_matches=[RecentMatchOut.model_validate(m) for m in item.recent_matches],
        )


class WatchlistOut(BaseModel):
    items: list[WatchlistItemOut]
    # Matches recorded in the last 7 days.
    matches_this_week: int
    # Cases with at least one match.
    cases_flagged: int


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    title: str
    body: str
    # App path to open (for example the matched case).
    link: str | None
    created_at: UtcDatetime
    read: bool


class NotificationsOut(BaseModel):
    items: list[NotificationOut]
    unread: int
