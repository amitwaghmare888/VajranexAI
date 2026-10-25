"""Workspace administration: the name, the members and their roles, and the audit log.

Admins rename the workspace and change a member's role or deactivate and reactivate them, never
their own account and never so that no active admin is left. Every change is audited. There are
no email invitations (future scope): members are created on the server (`just seed`).
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlmodel import Session

from app.core.clock import as_utc
from app.core.errors import NotFound, ValidationFailed
from app.repositories.audit_log import AuditLogRepository
from app.repositories.base import Page
from app.repositories.models import AuditAction, AuditLogEntry, Role, User, Workspace
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.repositories.workspaces import WorkspaceRepository
from app.services.auth_service import Principal

OWN_ACCOUNT_MESSAGE = "You cannot change your own role or deactivate your own account."
LAST_ADMIN_MESSAGE = "The workspace needs at least one active admin."


@dataclass(frozen=True, slots=True)
class Member:
    """A member row. `last_active_at` is their last sign-in or session refresh (None: never)."""

    user: User
    last_active_at: datetime | None


@dataclass(frozen=True, slots=True)
class AuditView:
    """An audit entry with the acting member's name and email (None for system events)."""

    entry: AuditLogEntry
    actor_name: str | None
    actor_email: str | None


class WorkspaceService:
    """Methods that change something commit; every lookup is scoped to the caller's workspace."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._workspaces = WorkspaceRepository(session)
        self._users = UserRepository(session)
        self._tokens = RefreshTokenRepository(session)
        self._audit = AuditLogRepository(session)

    def rename(self, principal: Principal, name: str, ip: str | None) -> Workspace:
        """Rename the caller's workspace (admins; the router checks the role) and audit it."""
        workspace = self._workspaces.get(principal.workspace_id)
        if workspace is None:
            raise NotFound("Workspace not found")
        previous = workspace.name
        workspace.name = name
        self._session.add(workspace)
        self._audit.record(
            action="update",
            target_type="workspace",
            target_id=workspace.id,
            workspace_id=workspace.id,
            actor_user_id=principal.user_id,
            ip=ip,
            detail={"field": "name", "from": previous, "to": name},
        )
        self._session.commit()
        return workspace

    def members(self, workspace_id: str) -> list[Member]:
        """Every member, oldest account first, with when they were last active."""
        users = self._users.in_workspace(workspace_id)
        last = self._tokens.last_issued(user.id for user in users)
        return [Member(user, _utc(last.get(user.id))) for user in users]

    def update_member(
        self,
        principal: Principal,
        user_id: str,
        *,
        role: Role | None,
        active: bool | None,
        ip: str | None,
    ) -> Member:
        """Change a member's role and/or active state; each change is its own audit entry.
        Deactivating ends the member's sessions at once.

        Raises:
            NotFound: no such member in the caller's workspace.
            ValidationFailed: the caller's own account, or no active admin would be left.
        """
        user = self._users.get(user_id)
        if user is None or user.workspace_id != principal.workspace_id:
            raise NotFound("Member not found")
        if user.id == principal.user_id:
            raise ValidationFailed(OWN_ACCOUNT_MESSAGE)
        demoted = role is not None and role != "admin"
        removes_admin = user.role == "admin" and user.is_active and (demoted or active is False)
        if removes_admin and not self._other_active_admin(user):
            raise ValidationFailed(LAST_ADMIN_MESSAGE)
        if role is not None and role != user.role:
            self._record(principal, user, "role_change", ip, {"from": user.role, "to": role})
            user.role = role
        if active is not None and active != user.is_active:
            self._record(principal, user, "reactivate" if active else "deactivate", ip, {})
            user.is_active = active
            if not active:
                self._tokens.revoke_user(user.id, now=datetime.now(UTC))
        self._session.add(user)
        self._session.commit()
        last = self._tokens.last_issued([user.id]).get(user.id)
        return Member(user, _utc(last))

    def audit_log(
        self,
        workspace_id: str,
        *,
        limit: int,
        cursor: str | None,
        action: str | None,
        actor_user_id: str | None,
    ) -> Page[AuditView]:
        """One page of the workspace's audit entries, newest first, with actor names.

        Raises:
            ValidationFailed: a cursor that does not name an entry of this workspace.
        """
        page = self._audit.list_for_workspace(
            workspace_id, limit=limit, cursor=cursor, action=action, actor_user_id=actor_user_id
        )
        users = {user.id: user for user in self._users.in_workspace(workspace_id)}
        items = []
        for entry in page.items:
            actor = users.get(entry.actor_user_id or "")
            items.append(
                AuditView(entry, actor.name if actor else None, actor.email if actor else None)
            )
        return Page(items=items, next_cursor=page.next_cursor)

    def _other_active_admin(self, user: User) -> bool:
        return any(
            other.id != user.id and other.role == "admin"
            for other in self._users.active_in_workspace(user.workspace_id)
        )

    def _record(
        self,
        principal: Principal,
        user: User,
        action: AuditAction,
        ip: str | None,
        detail: dict[str, str],
    ) -> None:
        self._audit.record(
            action=action,
            target_type="user",
            target_id=user.id,
            workspace_id=principal.workspace_id,
            actor_user_id=principal.user_id,
            ip=ip,
            detail=detail,
        )


def _utc(value: datetime | None) -> datetime | None:
    return as_utc(value) if value is not None else None
