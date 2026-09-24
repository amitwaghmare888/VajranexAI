"""Cases: the root of every provenance chain, owned by one workspace."""

from sqlmodel import Session, col, or_, select

from app.core.errors import ValidationFailed
from app.repositories.base import DEFAULT_PAGE_SIZE, Page, clamp_limit, get_scoped
from app.repositories.models import Case, CaseStatus


class CaseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, *, workspace_id: str, title: str, status: CaseStatus = "open") -> Case:
        """Insert a new case and return it (flushed, not committed)."""
        case = Case(workspace_id=workspace_id, title=title, status=status)
        self._session.add(case)
        self._session.flush()
        return case

    def get(self, workspace_id: str, case_id: str) -> Case | None:
        """Return the case, or None if it does not exist in this workspace."""
        return get_scoped(self._session, Case, workspace_id, case_id)

    def list(
        self, workspace_id: str, *, limit: int = DEFAULT_PAGE_SIZE, cursor: str | None = None
    ) -> Page[Case]:
        """List cases newest first. `cursor` is the `next_cursor` of the previous page.

        Raises:
            ValidationFailed: the cursor does not name a case in this workspace.
        """
        limit = clamp_limit(limit)
        query = select(Case).where(Case.workspace_id == workspace_id)
        if cursor is not None:
            anchor = self.get(workspace_id, cursor)
            if anchor is None:
                raise ValidationFailed("Invalid cursor")
            query = query.where(
                or_(
                    col(Case.created_at) < anchor.created_at,
                    (col(Case.created_at) == anchor.created_at) & (col(Case.id) < anchor.id),
                )
            )
        query = query.order_by(col(Case.created_at).desc(), col(Case.id).desc()).limit(limit + 1)
        rows = list(self._session.exec(query))
        next_cursor = rows[limit - 1].id if len(rows) > limit else None
        return Page(items=rows[:limit], next_cursor=next_cursor)
