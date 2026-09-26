"""Workspaces: the tenant boundary every other row is scoped by."""

from sqlmodel import Session

from app.repositories.models import Workspace


class WorkspaceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, *, name: str) -> Workspace:
        """Insert a workspace and return it (flushed, not committed)."""
        workspace = Workspace(name=name)
        self._session.add(workspace)
        self._session.flush()
        return workspace

    def get(self, workspace_id: str) -> Workspace | None:
        """Return the workspace, or None if it does not exist."""
        return self._session.get(Workspace, workspace_id)
