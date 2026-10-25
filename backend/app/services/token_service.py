"""Session tokens: short-lived access JWTs and rotating refresh JWTs with reuse detection.

Every refresh token is single-use. Refreshing marks it used and issues a successor in the same
family. If a used token comes back:
- within the grace window, and its successor has not been used yet, the caller gets that same
  successor again (two tabs refreshing at once is normal, not an attack);
- otherwise the token was probably stolen, so the whole family is revoked and both the thief and
  the victim have to sign in again.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlmodel import Session

from app.core.clock import Clock, as_utc
from app.core.errors import AuthenticationRequired
from app.core.security import InvalidTokenError, TokenClaims, TokenCodec
from app.repositories.models import RefreshToken, User, new_id
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository

SESSION_EXPIRED_MESSAGE = "Your session has expired. Sign in again."


@dataclass(frozen=True, slots=True)
class TokenPolicy:
    """Lifetimes from settings (ACCESS_TOKEN_TTL_MINUTES, REFRESH_TOKEN_TTL_DAYS, ...)."""

    access_ttl: timedelta
    refresh_ttl: timedelta
    reuse_grace: timedelta


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    """A token pair plus expiry times (the api layer turns these into cookie lifetimes)."""

    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime


class RefreshTokenReusedError(Exception):
    """A used refresh token was replayed outside the grace window; its family is now revoked."""

    def __init__(self, user: User, family_id: str) -> None:
        super().__init__("refresh token reuse")
        self.user = user
        self.family_id = family_id


class TokenService:
    """Issues, rotates, revokes and verifies tokens. Flushes; the caller commits."""

    def __init__(
        self, session: Session, *, codec: TokenCodec, policy: TokenPolicy, clock: Clock
    ) -> None:
        self._tokens = RefreshTokenRepository(session)
        self._users = UserRepository(session)
        self._codec = codec
        self._policy = policy
        self._clock = clock

    def issue(self, user: User) -> IssuedTokens:
        """Start a new token family for a fresh login or signup."""
        now = _whole_seconds(self._clock())
        refresh = self._record_refresh(user, family_id=new_id(), jti=new_id(), now=now)
        return self._pair(user, now, refresh)

    def restart_sessions(self, user: User) -> IssuedTokens:
        """End every session of `user` and start a new one (after a password change): all
        refresh tokens are revoked and access tokens issued before now are refused."""
        now = _whole_seconds(self._clock())
        self._tokens.revoke_user(user.id, now=now)
        user.sessions_valid_after = now
        refresh = self._record_refresh(user, family_id=new_id(), jti=new_id(), now=now)
        return self._pair(user, now, refresh)

    def rotate(self, refresh_token: str) -> tuple[User, IssuedTokens]:
        """Exchange a refresh token for a new pair.

        Raises:
            AuthenticationRequired: the token is invalid, expired, revoked, or its user is
                inactive.
            RefreshTokenReusedError: reuse detected; the family has been revoked (flushed).
        """
        now = _whole_seconds(self._clock())
        row, user = self._load(refresh_token, now)
        successor_jti = new_id()
        if self._tokens.claim_rotation(row.jti, successor_jti=successor_jti, now=now):
            successor = self._record_refresh(user, row.family_id, successor_jti, now)
            return user, self._pair(user, now, successor)

        # Someone already rotated this token (or revoked the family) since we read it.
        current = self._tokens.get(row.jti)
        if current is None or current.revoked_at is not None:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE)
        in_grace = self._grace_successor(current, now)
        if in_grace is not None:
            return user, self._pair(user, now, in_grace)
        self._tokens.revoke_family(current.family_id, now=now)
        raise RefreshTokenReusedError(user, current.family_id)

    def revoke(self, refresh_token: str) -> User | None:
        """Revoke the family of `refresh_token` (logout). Returns its user, or None if invalid."""
        now = _whole_seconds(self._clock())
        try:
            row, user = self._load(refresh_token, now)
        except AuthenticationRequired:
            return None
        self._tokens.revoke_family(row.family_id, now=now)
        return user

    def verify_access(self, access_token: str) -> TokenClaims:
        """Decode an access token.

        Raises:
            AuthenticationRequired: invalid or expired.
        """
        try:
            return self._codec.decode(access_token, expected_type="access", now=self._clock())
        except InvalidTokenError as exc:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE) from exc

    def _load(self, refresh_token: str, now: datetime) -> tuple[RefreshToken, User]:
        """Decode the token and load its ledger row and active user."""
        try:
            claims = self._codec.decode(refresh_token, expected_type="refresh", now=now)
        except InvalidTokenError as exc:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE) from exc
        row = self._tokens.get(claims.token_id)
        if row is None or row.user_id != claims.subject or row.family_id != claims.family:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE)
        user = self._users.get(row.user_id)
        if user is None or not user.is_active or row.revoked_at is not None:
            raise AuthenticationRequired(SESSION_EXPIRED_MESSAGE)
        return row, user

    def _grace_successor(self, row: RefreshToken, now: datetime) -> RefreshToken | None:
        """The successor of `row` if `row` is the immediately previous token and still in grace."""
        if row.used_at is None or row.replaced_by_jti is None:
            return None
        if now - as_utc(row.used_at) > self._policy.reuse_grace:
            return None
        successor = self._tokens.get(row.replaced_by_jti)
        if successor is None or successor.used_at is not None or successor.revoked_at is not None:
            return None
        return successor if as_utc(successor.expires_at) > now else None

    def _record_refresh(self, user: User, family_id: str, jti: str, now: datetime) -> RefreshToken:
        return self._tokens.create(
            jti=jti,
            family_id=family_id,
            user_id=user.id,
            issued_at=now,
            expires_at=now + self._policy.refresh_ttl,
        )

    def _pair(self, user: User, now: datetime, refresh: RefreshToken) -> IssuedTokens:
        access_expires = now + self._policy.access_ttl
        access = TokenClaims(
            type="access",
            subject=user.id,
            workspace_id=user.workspace_id,
            token_id=new_id(),
            issued_at=int(now.timestamp()),
            expires_at=int(access_expires.timestamp()),
            role=user.role,
        )
        refresh_expires = as_utc(refresh.expires_at)
        # Re-signing the same stored values yields the identical token string (grace window).
        refresh_claims = TokenClaims(
            type="refresh",
            subject=user.id,
            workspace_id=user.workspace_id,
            token_id=refresh.jti,
            issued_at=int(as_utc(refresh.issued_at).timestamp()),
            expires_at=int(refresh_expires.timestamp()),
            family=refresh.family_id,
        )
        return IssuedTokens(
            access_token=self._codec.encode(access),
            access_expires_at=access_expires,
            refresh_token=self._codec.encode(refresh_claims),
            refresh_expires_at=refresh_expires,
        )


def _whole_seconds(value: datetime) -> datetime:
    """Drop sub-second precision so stored timestamps match the integer JWT claims."""
    return datetime.fromtimestamp(int(value.timestamp()), UTC)
