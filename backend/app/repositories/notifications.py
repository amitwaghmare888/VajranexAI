"""In-app notifications, one row per recipient."""

from collections.abc import Sequence

from sqlmodel import Session, col, func, select, update

from app.repositories.models import Notification, utcnow


class NotificationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        workspace_id: str,
        user_id: str,
        kind: str,
        title: str,
        body: str,
        link: str | None,
    ) -> Notification:
        notification = Notification(
            workspace_id=workspace_id, user_id=user_id, kind=kind, title=title, body=body, link=link
        )
        self._session.add(notification)
        self._session.flush()
        return notification

    def list_for_user(self, workspace_id: str, user_id: str, limit: int) -> Sequence[Notification]:
        """The user's newest notifications."""
        query = (
            select(Notification)
            .where(Notification.workspace_id == workspace_id, Notification.user_id == user_id)
            .order_by(col(Notification.created_at).desc(), col(Notification.id))
            .limit(limit)
        )
        return list(self._session.exec(query))

    def unread_count(self, workspace_id: str, user_id: str) -> int:
        query = select(func.count()).where(
            Notification.workspace_id == workspace_id,
            Notification.user_id == user_id,
            col(Notification.read_at).is_(None),
        )
        return int(self._session.exec(query).one())

    def mark_read(self, workspace_id: str, user_id: str, notification_id: str | None) -> int:
        """Mark one notification (or all, when `notification_id` is None) read; returns how many
        changed. Other users' notifications are never touched."""
        statement = (
            update(Notification)
            .where(
                col(Notification.workspace_id) == workspace_id,
                col(Notification.user_id) == user_id,
                col(Notification.read_at).is_(None),
            )
            .values(read_at=utcnow())
        )
        if notification_id is not None:
            statement = statement.where(col(Notification.id) == notification_id)
        result = self._session.exec(statement)
        self._session.flush()
        return int(result.rowcount)
