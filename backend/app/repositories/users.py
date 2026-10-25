"""User accounts.

Unlike provenance rows, a user is looked up by email across all workspaces: that lookup is what
decides which workspace a login belongs to. Callers pass emails already lowercased.
"""

from collections.abc import Sequence

from sqlmodel import Session, col, select

from app.repositories.models import Role, User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self, *, workspace_id: str, email: str, name: str, password_hash: str, role: Role
    ) -> User:
        """Insert a user (flushed, not committed).

        Raises:
            sqlalchemy.exc.IntegrityError: the email is already registered.
        """
        user = User(
            workspace_id=workspace_id,
            email=email,
            name=name,
            password_hash=password_hash,
            role=role,
        )
        self._session.add(user)
        self._session.flush()
        return user

    def get(self, user_id: str) -> User | None:
        """Return the user by id, or None."""
        return self._session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return the user with this (lowercased) email, or None."""
        return self._session.exec(select(User).where(User.email == email)).first()

    def get_in_workspace(self, workspace_id: str, email: str) -> User | None:
        """Return the user with this email only if they belong to `workspace_id`."""
        user = self.get_by_email(email)
        return user if user is not None and user.workspace_id == workspace_id else None

    def active_in_workspace(self, workspace_id: str) -> Sequence[User]:
        """Active members of a workspace (notification recipients)."""
        query = select(User).where(User.workspace_id == workspace_id, col(User.is_active))
        return list(self._session.exec(query))

    def in_workspace(self, workspace_id: str) -> Sequence[User]:
        """Every member of a workspace, active or not, oldest account first."""
        query = (
            select(User)
            .where(User.workspace_id == workspace_id)
            .order_by(col(User.created_at), col(User.id))
        )
        return list(self._session.exec(query))
