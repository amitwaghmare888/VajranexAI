"""Demo accounts for `just seed`: one workspace with an admin and an investigator.

Idempotent: existing accounts are left untouched (passwords are never reset), missing ones are
created in the workspace of the accounts that already exist.
"""

from dataclasses import dataclass
from typing import Literal

from sqlmodel import Session

from app.core.errors import ValidationFailed
from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, PasswordHasher
from app.repositories.models import Role, Workspace
from app.repositories.users import UserRepository
from app.repositories.workspaces import WorkspaceRepository


@dataclass(frozen=True, slots=True)
class DemoAccount:
    email: str
    name: str
    password: str
    role: Role


@dataclass(frozen=True, slots=True)
class SeedOutcome:
    email: str
    role: Role
    status: Literal["created", "exists"]


class SeedService:
    def __init__(self, session: Session, hasher: PasswordHasher) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._workspaces = WorkspaceRepository(session)
        self._hasher = hasher

    def ensure_demo_workspace(
        self, *, workspace_name: str, accounts: list[DemoAccount]
    ) -> list[SeedOutcome]:
        """Create the demo workspace and any missing accounts, then commit.

        Raises:
            ValidationFailed: a password is missing or violates the password policy.
        """
        for account in accounts:
            if not PASSWORD_MIN_LENGTH <= len(account.password) <= PASSWORD_MAX_LENGTH:
                raise ValidationFailed(
                    f"Demo password for {account.email} must be {PASSWORD_MIN_LENGTH} to "
                    f"{PASSWORD_MAX_LENGTH} characters (set it in .env)."
                )
        workspace = self._find_or_create_workspace(workspace_name, accounts)
        outcomes = [self._ensure_account(workspace, account) for account in accounts]
        self._session.commit()
        return outcomes

    def _find_or_create_workspace(self, name: str, accounts: list[DemoAccount]) -> Workspace:
        for account in accounts:
            user = self._users.get_by_email(account.email.lower())
            workspace = self._workspaces.get(user.workspace_id) if user else None
            if workspace is not None:
                return workspace
        return self._workspaces.create(name=name)

    def _ensure_account(self, workspace: Workspace, account: DemoAccount) -> SeedOutcome:
        email = account.email.lower()
        if self._users.get_by_email(email) is not None:
            return SeedOutcome(email=email, role=account.role, status="exists")
        self._users.create(
            workspace_id=workspace.id,
            email=email,
            name=account.name,
            password_hash=self._hasher.hash(account.password),
            role=account.role,
        )
        return SeedOutcome(email=email, role=account.role, status="created")
