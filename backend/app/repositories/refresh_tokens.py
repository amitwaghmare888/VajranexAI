"""Refresh-token ledger used for rotation and reuse detection (see RefreshToken)."""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, update
from sqlmodel import Session, col, select

from app.repositories.models import RefreshToken


class RefreshTokenRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        jti: str,
        family_id: str,
        user_id: str,
        issued_at: datetime,
        expires_at: datetime,
    ) -> RefreshToken:
        """Record a newly issued token (flushed, not committed)."""
        token = RefreshToken(
            jti=jti,
            family_id=family_id,
            user_id=user_id,
            issued_at=issued_at,
            expires_at=expires_at,
        )
        self._session.add(token)
        self._session.flush()
        return token

    def get(self, jti: str) -> RefreshToken | None:
        """Return the token row, or None if this id was never issued."""
        return self._session.get(RefreshToken, jti)

    def claim_rotation(self, jti: str, *, successor_jti: str, now: datetime) -> bool:
        """Mark `jti` used and point it at its successor, only if nobody did so first.

        A single conditional UPDATE, so two concurrent refreshes with the same token cannot
        both win and fork the family.

        Returns:
            True when this call performed the rotation.
        """
        result = self._session.execute(
            update(RefreshToken)
            .where(col(RefreshToken.jti) == jti)
            .where(col(RefreshToken.used_at).is_(None))
            .where(col(RefreshToken.revoked_at).is_(None))
            .values(used_at=now, replaced_by_jti=successor_jti)
        )
        self._session.expire_all()
        rowcount: int = result.rowcount  # type: ignore[attr-defined]  # UPDATE yields a CursorResult
        return rowcount == 1

    def revoke_family(self, family_id: str, *, now: datetime) -> None:
        """Revoke every not-yet-revoked token in the family."""
        self._session.execute(
            update(RefreshToken)
            .where(col(RefreshToken.family_id) == family_id)
            .where(col(RefreshToken.revoked_at).is_(None))
            .values(revoked_at=now)
        )
        self._session.expire_all()

    def revoke_user(self, user_id: str, *, now: datetime) -> None:
        """Revoke every not-yet-revoked token of the user (all their sessions)."""
        self._session.execute(
            update(RefreshToken)
            .where(col(RefreshToken.user_id) == user_id)
            .where(col(RefreshToken.revoked_at).is_(None))
            .values(revoked_at=now)
        )
        self._session.expire_all()

    def last_issued(self, user_ids: Iterable[str]) -> dict[str, datetime]:
        """When each user last signed in or refreshed a session (users without one are absent)."""
        ids = set(user_ids)
        if not ids:
            return {}
        query = (
            select(RefreshToken.user_id, func.max(RefreshToken.issued_at))
            .where(col(RefreshToken.user_id).in_(ids))
            .group_by(col(RefreshToken.user_id))
        )
        return dict(self._session.exec(query).all())
