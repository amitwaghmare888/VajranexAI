"""Security audit trail for authentication events (security-hardening: who did what, from where).

Entries never contain passwords, tokens or a typed email in clear text: a failed login stores
only a SHA-256 of the normalised email, since users sometimes type their password into the
email field. Methods flush; the calling service commits.
"""

from collections.abc import Sequence
from typing import Literal

from sqlmodel import Session

from app.core.hashing import sha256_bytes
from app.repositories.audit_log import AuditLogRepository
from app.repositories.models import AuditAction, AuditLogEntry, User

LoginFailureReason = Literal["invalid_credentials", "rate_limited"]


class AuditService:
    def __init__(self, session: Session) -> None:
        self._log = AuditLogRepository(session)

    def signup(self, user: User, *, ip: str | None) -> None:
        """A new account (and its workspace) was created."""
        self._user_event("signup", user, ip=ip)

    def login(self, user: User, *, ip: str | None) -> None:
        """A successful sign-in."""
        self._user_event("login", user, ip=ip)

    def logout(self, user: User, *, ip: str | None) -> None:
        """A sign-out that revoked a session."""
        self._user_event("logout", user, ip=ip)

    def token_reuse(self, user: User, *, family_id: str, ip: str | None) -> None:
        """A used refresh token was replayed; the session family was revoked."""
        self._user_event("token_reuse", user, ip=ip, detail={"family_id": family_id})

    def login_failed(
        self, *, email: str, reason: LoginFailureReason, ip: str | None, user: User | None
    ) -> None:
        """A rejected sign-in. `user` is the account the email matched, if any."""
        self._log.record(
            action="login_failed",
            target_type="user",
            target_id=user.id if user else None,
            workspace_id=user.workspace_id if user else None,
            actor_user_id=None,
            ip=ip,
            detail={"reason": reason, "email_sha256": sha256_bytes(email.encode())},
        )

    def recent(self, workspace_id: str, *, limit: int) -> Sequence[AuditLogEntry]:
        """Newest entries of one workspace."""
        return self._log.list_for_workspace(workspace_id, limit=limit)

    def _user_event(
        self,
        action: AuditAction,
        user: User,
        *,
        ip: str | None,
        detail: dict[str, str] | None = None,
    ) -> None:
        self._log.record(
            action=action,
            target_type="user",
            target_id=user.id,
            workspace_id=user.workspace_id,
            actor_user_id=user.id,
            ip=ip,
            detail=dict(detail or {}),
        )
