"""Cases: the root of every provenance chain, owned by one workspace."""

from collections.abc import Sequence

from sqlmodel import Session, col, func, or_, select

from app.core.errors import ValidationFailed
from app.repositories.base import DEFAULT_PAGE_SIZE, Page, clamp_limit, get_scoped
from app.repositories.models import Case, CaseStatus, Evidence, KgEdge, utcnow

REFERENCE_PREFIX = "VX"


class CaseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        workspace_id: str,
        title: str,
        description: str | None = None,
        status: CaseStatus = "open",
    ) -> Case:
        """Insert a new case with the workspace's next reference; return it (flushed).

        The reference is unique per workspace (database constraint); SQLite serialises writers,
        so two creates cannot read the same "latest" number.
        """
        now = utcnow()
        case = Case(
            workspace_id=workspace_id,
            reference=self.next_reference(workspace_id, now.year),
            title=title,
            description=description,
            status=status,
            created_at=now,
            updated_at=now,
        )
        self._session.add(case)
        self._session.flush()
        return case

    def next_reference(self, workspace_id: str, year: int) -> str:
        """The reference one above the workspace's highest "VX-<year>-<NNNN>" for that year."""
        prefix = f"{REFERENCE_PREFIX}-{year}-"
        latest = self._session.exec(
            select(func.max(Case.reference)).where(
                Case.workspace_id == workspace_id, col(Case.reference).startswith(prefix)
            )
        ).one()
        number = int(latest.removeprefix(prefix)) + 1 if latest else 1
        return f"{prefix}{number:04d}"

    def get(self, workspace_id: str, case_id: str) -> Case | None:
        """Return the case, or None if it does not exist in this workspace."""
        return get_scoped(self._session, Case, workspace_id, case_id)

    def list(
        self,
        workspace_id: str,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        cursor: str | None = None,
        stage: str | None = None,
        entity_key: str | None = None,
    ) -> Page[Case]:
        """List cases newest first. `cursor` is the `next_cursor` of the previous page; `stage`
        keeps cases at that current stage, `entity_key` cases whose graph mentions the entity.

        Raises:
            ValidationFailed: the cursor does not name a case in this workspace.
        """
        limit = clamp_limit(limit)
        query = select(Case).where(Case.workspace_id == workspace_id)
        if stage is not None:
            query = query.where(Case.current_stage == stage)
        if entity_key is not None:
            mentioning = select(KgEdge.case_id).where(
                KgEdge.workspace_id == workspace_id,
                KgEdge.rel == "MENTIONS",
                KgEdge.dst_key == entity_key,
            )
            query = query.where(col(Case.id).in_(mentioning))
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

    def touch(self, case: Case) -> None:
        """Set `updated_at` to now (new evidence, finished run)."""
        case.updated_at = utcnow()
        self._session.add(case)
        self._session.flush()

    def evidence_counts(self, workspace_id: str, case_ids: Sequence[str]) -> dict[str, int]:
        """Number of top-level evidence items per case id (derived items such as chat messages
        and OCR text are not counted; cases without evidence are absent)."""
        if not case_ids:
            return {}
        query = (
            select(Evidence.case_id, func.count())
            .where(
                Evidence.workspace_id == workspace_id,
                col(Evidence.case_id).in_(case_ids),
                col(Evidence.parent_evidence_id).is_(None),
            )
            .group_by(col(Evidence.case_id))
        )
        return dict(self._session.exec(query).all())
