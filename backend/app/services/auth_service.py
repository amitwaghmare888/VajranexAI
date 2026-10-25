"""Sign up, sign in, refresh, sign out and request authentication.

Error messages are deliberately generic: a failed sign-in never says whether the email exists,
and a rejected sign-up never says the email is taken.
"""

from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.clock import as_utc
from app.core.errors import (
    AuthenticationRequired,
    PermissionDenied,
    RateLimited,
    ValidationFailed,
)
from app.core.security import PasswordHasher
from app.repositories.models import ROLES, Role, User
from app.repositories.users import UserRepository
from app.repositories.workspaces import WorkspaceRepository
from app.services.audit_service import AuditService
from app.services.token_service import (
    SESSION_EXPIRED_MESSAGE,
    IssuedTokens,
    RefreshTokenReusedError,
    TokenService,
)

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password."
SIGNUP_REJECTED_MESSAGE = "Could not create an account with these details."
SIGN_IN_REQUIRED_MESSAGE = "Sign in to continue."
CURRENT_MISMATCH_MESSAGE = "The current password is not correct."
UNCHANGED_MESSAGE = "Choose a new password that differs from the current one."


class AttemptLimiter(Protocol):
    """Rate limiter contract (see `app.infra.rate_limit.SlidingWindowRateLimiter`)."""

    def hit(self, key: str) -> int | None:
        """Record an attempt; return None if allowed, else seconds until the next is allowed."""
        ...


@dataclass(frozen=True, slots=True)
class Principal:
    """The authenticated caller of a request. `role` is read from the database each request."""

    user_id: str
    workspace_id: str
    role: Role


@dataclass(frozen=True, slots=True)
class Account:
    """What the signed-in user may know about themselves (`GET /auth/me`)."""

    user_id: str
    email: str
    name: str
    role: Role
    workspace_id: str
    workspace_name: str


@dataclass(frozen=True, slots=True)
class AuthResult:
    account: Account
    tokens: IssuedTokens


class AuthService:
    """Account and session use cases. Owns the transaction: every write path commits."""

    def __init__(
        self,
        session: Session,
        *,
        hasher: PasswordHasher,
        tokens: TokenService,
        login_limiter: AttemptLimiter,
        signup_limiter: AttemptLimiter,
        signup_enabled: bool,
    ) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._workspaces = WorkspaceRepository(session)
        self._audit = AuditService(session)
        self._hasher = hasher
        self._tokens = tokens
        self._login_limiter = login_limiter
        self._signup_limiter = signup_limiter
        self._signup_enabled = signup_enabled

    def signup(
        self, *, name: str, email: str, password: str, workspace_name: str, ip: str | None
    ) -> AuthResult:
        """Create a workspace with the new user as its admin, and sign them in.

        Raises:
            PermissionDenied: sign-up is disabled by configuration.
            RateLimited: too many sign-ups from this IP.
            ValidationFailed: the account cannot be created (e.g. email taken); generic message.
        """
        if not self._signup_enabled:
            raise PermissionDenied("Sign up is disabled on this server.")
        self._check_limit(self._signup_limiter, ip or "unknown", "sign-up")
        email = email.strip().lower()
        # Hash before the existence check so both outcomes take the same time.
        password_hash = self._hasher.hash(password)
        if self._users.get_by_email(email) is not None:
            raise ValidationFailed(SIGNUP_REJECTED_MESSAGE)
        try:
            workspace = self._workspaces.create(name=workspace_name.strip())
            user = self._users.create(
                workspace_id=workspace.id,
                email=email,
                name=name.strip(),
                password_hash=password_hash,
                role="admin",
            )
        except IntegrityError as exc:  # lost a race for the same email
            self._session.rollback()
            raise ValidationFailed(SIGNUP_REJECTED_MESSAGE) from exc
        self._audit.signup(user, ip=ip)
        return self._start_session(user)

    def login(self, *, email: str, password: str, ip: str | None) -> AuthResult:
        """Verify credentials and start a new session.

        Raises:
            RateLimited: more than the allowed attempts for this IP and email in the window.
            AuthenticationRequired: wrong email or password, or the account is inactive.
        """
        email = email.strip().lower()
        user = self._users.get_by_email(email)
        try:
            self._check_limit(self._login_limiter, f"{ip or 'unknown'}|{email}", "sign-in")
        except RateLimited:
            self._audit.login_failed(email=email, reason="rate_limited", ip=ip, user=user)
            self._session.commit()
            raise
        if user is None:
            self._hasher.burn(password)
            valid = False
        else:
            valid = self._hasher.verify(user.password_hash, password) and user.is_active
        if user is None or not valid:
            self._audit.login_failed(email=email, reason="invalid_credentials", ip=ip, user=user)
            self._session.commit()
            raise AuthenticationRequired(INVALID_CREDENTIALS_MESSAGE)
        self._audit.login(user, ip=ip)
        return self._start_session(user)

    def refresh(self, refresh_token: str | None, *, ip: str | None) -> AuthResult:
        """Rotate the refresh token and issue a new access token.

        Raises:
            AuthenticationRequired: no, invalid, expired, revoked or replayed token, or the user
                is inactive. A replay also revokes the session family and is audited.
        """
        if not refresh_token:
            raise AuthenticationRequired(SIGN_IN_REQUIRED_MESSAGE)
        try:
            user, tokens = self._tokens.rotate(refresh_token)
        except RefreshTokenReusedError as reuse:
            self._audit.token_reuse(reuse.user, family_id=reuse.family_id, ip=ip)
            self._session.commit()
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE) from reuse
        self._session.commit()
        return AuthResult(account=self._account_of(user), tokens=tokens)

    def logout(self, refresh_token: str | None, *, ip: str | None) -> None:
        """Revoke the session family, if the token identifies one. Never fails."""
        if not refresh_token:
            return
        user = self._tokens.revoke(refresh_token)
        if user is not None:
            self._audit.logout(user, ip=ip)
        self._session.commit()

    def change_password(
        self, principal: Principal, *, current: str, new: str, ip: str | None
    ) -> AuthResult:
        """Replace the caller's password and end their other sessions; this one continues with
        new tokens. The new password follows the sign-up policy (checked by the request body).

        Raises:
            RateLimited: too many attempts for this account (the sign-in limit).
            ValidationFailed: the current password is wrong, or the new one equals it.
        """
        user = self._users.get(principal.user_id)
        if user is None:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE)
        self._check_limit(self._login_limiter, f"password|{user.id}", "password change")
        if not self._hasher.verify(user.password_hash, current):
            raise ValidationFailed(CURRENT_MISMATCH_MESSAGE)
        if current == new:
            raise ValidationFailed(UNCHANGED_MESSAGE)
        user.password_hash = self._hasher.hash(new)
        tokens = self._tokens.restart_sessions(user)
        self._session.add(user)
        self._audit.password_change(user, ip=ip)
        self._session.commit()
        return AuthResult(account=self._account_of(user), tokens=tokens)

    def authenticate(self, access_token: str | None) -> Principal:
        """Resolve the caller of a request from its access token.

        Raises:
            AuthenticationRequired: missing or invalid token, or the user is gone or inactive.
        """
        if not access_token:
            raise AuthenticationRequired(SIGN_IN_REQUIRED_MESSAGE)
        claims = self._tokens.verify_access(access_token)
        user = self._users.get(claims.subject)
        if (
            user is None
            or not user.is_active
            or user.workspace_id != claims.workspace_id
            or _issued_before_reset(user, claims.issued_at)
        ):
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE)
        return Principal(user_id=user.id, workspace_id=user.workspace_id, role=role_of(user))

    def session_account(self, access_token: str | None) -> Account | None:
        """The signed-in account, or None when there is no valid session (never raises 401).

        Used by `GET /auth/session`, which answers "am I signed in?" without an error status.
        """
        try:
            principal = self.authenticate(access_token)
        except AuthenticationRequired:
            return None
        return self.account(principal)

    def account(self, principal: Principal) -> Account:
        """Profile of the authenticated caller."""
        user = self._users.get(principal.user_id)
        if user is None:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE)
        return self._account_of(user)

    def _start_session(self, user: User) -> AuthResult:
        tokens = self._tokens.issue(user)
        self._session.commit()
        return AuthResult(account=self._account_of(user), tokens=tokens)

    def _account_of(self, user: User) -> Account:
        workspace = self._workspaces.get(user.workspace_id)
        return Account(
            user_id=user.id,
            email=user.email,
            name=user.name,
            role=role_of(user),
            workspace_id=user.workspace_id,
            workspace_name=workspace.name if workspace else "",
        )

    @staticmethod
    def _check_limit(limiter: AttemptLimiter, key: str, action: str) -> None:
        retry_after = limiter.hit(key)
        if retry_after is not None:
            raise RateLimited(
                f"Too many {action} attempts. Try again in {retry_after} seconds.",
                retry_after_seconds=retry_after,
            )


def _issued_before_reset(user: User, issued_at: int) -> bool:
    """True for a token issued before the user's last password change."""
    valid_after = user.sessions_valid_after
    return valid_after is not None and issued_at < as_utc(valid_after).timestamp()


def role_of(user: User) -> Role:
    """Narrow the stored role string; an unknown value gets the least privilege."""
    for role in ROLES:
        if user.role == role:
            return role
    return "viewer"
