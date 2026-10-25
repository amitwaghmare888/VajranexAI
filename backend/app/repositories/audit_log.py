"""Append-only audit log: who viewed, exported, deleted or changed what, when and from where.

There is deliberately no update or delete method.
"""

from typing import Any

from sqlmodel import Session, col, or_, select

from app.core.errors import ValidationFailed
from app.repositories.base import DEFAULT_PAGE_SIZE, Page, clamp_limit
from app.repositories.models import AuditAction, AuditLogEntry


class AuditLogRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def record(
        self,
        *,
        action: AuditAction,
        target_type: str,
        target_id: str | None = None,
        workspace_id: str | None = None,
        actor_user_id: str | None = None,
        ip: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> AuditLogEntry:
        """Append one entry. `detail` must not contain secrets or raw evidence text."""
        entry = AuditLogEntry(
            action=action,
            target_type=target_type,
            target_id=target_id,
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            ip=ip,
            detail_json=detail or {},
        )
        self._session.add(entry)
        self._session.flush()
        return entry

    def list_for_workspace(
        self,
        workspace_id: str,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        cursor: str | None = None,
        action: str | None = None,
        actor_user_id: str | None = None,
    ) -> Page[AuditLogEntry]:
        """Entries of a workspace, newest first, optionally one action or one actor only.
        `cursor` is the `next_cursor` of the previous page.

        Raises:
            ValidationFailed: the cursor does not name an entry of this workspace.
        """
        limit = clamp_limit(limit)
        query = select(AuditLogEntry).where(AuditLogEntry.workspace_id == workspace_id)
        if action is not None:
            query = query.where(AuditLogEntry.action == action)
        if actor_user_id is not None:
            query = query.where(AuditLogEntry.actor_user_id == actor_user_id)
        if cursor is not None:
            anchor = self._session.get(AuditLogEntry, cursor)
            if anchor is None or anchor.workspace_id != workspace_id:
                raise ValidationFailed("Invalid cursor")
            query = query.where(
                or_(
                    col(AuditLogEntry.created_at) < anchor.created_at,
                    (col(AuditLogEntry.created_at) == anchor.created_at)
                    & (col(AuditLogEntry.id) < anchor.id),
                )
            )
        query = query.order_by(
            col(AuditLogEntry.created_at).desc(), col(AuditLogEntry.id).desc()
        ).limit(limit + 1)
        rows = list(self._session.exec(query))
        next_cursor = rows[limit - 1].id if len(rows) > limit else None
        return Page(items=rows[:limit], next_cursor=next_cursor)
