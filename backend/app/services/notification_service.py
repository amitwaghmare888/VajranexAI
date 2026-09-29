"""In-app notifications of the signed-in user: list with the unread count, mark read."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlmodel import Session

from app.repositories.models import Notification
from app.repositories.notifications import NotificationRepository
from app.services.auth_service import Principal

NOTIFICATION_PAGE = 20


@dataclass(frozen=True, slots=True)
class NotificationList:
    items: Sequence[Notification]
    unread: int


class NotificationService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._notifications = NotificationRepository(session)

    def list(self, principal: Principal, limit: int = NOTIFICATION_PAGE) -> NotificationList:
        """The caller's newest notifications and how many of all of theirs are unread."""
        ws, user = principal.workspace_id, principal.user_id
        return NotificationList(
            items=self._notifications.list_for_user(ws, user, limit),
            unread=self._notifications.unread_count(ws, user),
        )

    def mark_read(self, principal: Principal, notification_id: str) -> None:
        """Mark one of the caller's notifications read (idempotent; others' are never touched)."""
        self._notifications.mark_read(principal.workspace_id, principal.user_id, notification_id)
        self._session.commit()

    def mark_all_read(self, principal: Principal) -> None:
        self._notifications.mark_read(principal.workspace_id, principal.user_id, None)
        self._session.commit()
