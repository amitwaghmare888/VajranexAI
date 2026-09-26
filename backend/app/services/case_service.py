"""Case use cases. Read-only for now; creation and investigation arrive in Sprint 1."""

from sqlmodel import Session

from app.core.errors import NotFound
from app.repositories.cases import CaseRepository
from app.repositories.models import Case


class CaseService:
    def __init__(self, session: Session) -> None:
        self._cases = CaseRepository(session)

    def get(self, workspace_id: str, case_id: str) -> Case:
        """Return a case of `workspace_id`.

        Raises:
            NotFound: the case does not exist or belongs to another workspace (indistinguishable
                on purpose, so ids from other workspaces cannot be probed).
        """
        case = self._cases.get(workspace_id, case_id)
        if case is None:
            raise NotFound("Case not found")
        return case
