"""Append-only audit log: who viewed, exported, deleted or changed what, when and from where.

There is deliberately no update or delete method.
"""

from collections.abc import Sequence
from typing import Any

from sqlmodel import Session, col, select

from app.repositories.base import DEFAULT_PAGE_SIZE, clamp_limit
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
        self, workspace_id: str, *, limit: int = DEFAULT_PAGE_SIZE
    ) -> Sequence[AuditLogEntry]:
        """Most recent entries of a workspace, newest first."""
        query = (
            select(AuditLogEntry)
            .where(AuditLogEntry.workspace_id == workspace_id)
            .order_by(col(AuditLogEntry.created_at).desc(), col(AuditLogEntry.id).desc())
            .limit(clamp_limit(limit))
        )
        return list(self._session.exec(query))
