"""`/api/v1/watchlist` (identifiers marked malicious or suspicious) and `/api/v1/notifications`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import (
    ClientIpDep,
    CurrentPrincipal,
    NotificationServiceDep,
    WatchlistServiceDep,
    require_role,
)
from app.api.v1.dto.watchlist import (
    IdentifierType,
    NotificationOut,
    NotificationsOut,
    WatchlistCreateIn,
    WatchlistEntryOut,
    WatchlistItemOut,
    WatchlistOut,
    WatchlistStatusIn,
    WatchlistUpdateIn,
)
from app.services.auth_service import Principal

router = APIRouter(tags=["watchlist"])

Editor = Annotated[Principal, Depends(require_role("admin", "investigator"))]
MAX_QUERY_LENGTH = 200


@router.get("/watchlist")
def list_watchlist(
    principal: CurrentPrincipal,
    watchlist: WatchlistServiceDep,
    type: IdentifierType | None = None,
    status: WatchlistStatusIn | None = None,
    q: Annotated[str | None, Query(max_length=MAX_QUERY_LENGTH)] = None,
) -> WatchlistOut:
    """Entries (newest first) with match counts and recent matches, plus the week's matches
    and the number of cases flagged. Every member can read it."""
    view = watchlist.overview(principal.workspace_id, entity_type=type, status=status, query=q)
    return WatchlistOut(
        items=[WatchlistItemOut.of_item(item) for item in view.items],
        matches_this_week=view.matches_this_week,
        cases_flagged=view.cases_flagged,
    )


@router.post("/watchlist", status_code=status.HTTP_201_CREATED)
def add_to_watchlist(
    body: WatchlistCreateIn, principal: Editor, watchlist: WatchlistServiceDep, ip: ClientIpDep
) -> WatchlistItemOut:
    """Add an identifier (admins and investigators; audited). 422 for an invalid value, 409
    when it is already on the watchlist."""
    item = watchlist.create(
        principal,
        entity_type=body.type,
        value=body.value,
        status=body.status,
        note=body.note,
        ip=ip,
    )
    return WatchlistItemOut.of_item(item)


@router.patch("/watchlist/{entry_id}")
def update_watchlist_entry(
    entry_id: str,
    body: WatchlistUpdateIn,
    principal: Editor,
    watchlist: WatchlistServiceDep,
    ip: ClientIpDep,
) -> WatchlistEntryOut:
    """Change the status or note (admins and investigators; audited)."""
    entry = watchlist.update(principal, entry_id, status=body.status, note=body.note, ip=ip)
    return WatchlistEntryOut.of(entry)


@router.delete("/watchlist/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(
    entry_id: str, principal: Editor, watchlist: WatchlistServiceDep, ip: ClientIpDep
) -> None:
    """Remove an entry and its match history (admins and investigators; audited)."""
    watchlist.delete(principal, entry_id, ip)


@router.get("/notifications")
def list_notifications(
    principal: CurrentPrincipal, notifications: NotificationServiceDep
) -> NotificationsOut:
    """The caller's newest 20 notifications with read state, and their unread count."""
    result = notifications.list(principal)
    return NotificationsOut(
        items=[
            NotificationOut(
                id=n.id,
                kind=n.kind,
                title=n.title,
                body=n.body,
                link=n.link,
                created_at=n.created_at,
                read=n.read_at is not None,
            )
            for n in result.items
        ],
        unread=result.unread,
    )


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_notifications_read(
    principal: CurrentPrincipal, notifications: NotificationServiceDep
) -> None:
    notifications.mark_all_read(principal)


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_notification_read(
    notification_id: str, principal: CurrentPrincipal, notifications: NotificationServiceDep
) -> None:
    """Idempotent; another user's notification is never touched."""
    notifications.mark_read(principal, notification_id)
