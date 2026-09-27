"""Evidence rows: one per uploaded item, identified by the SHA-256 of its raw bytes."""

from collections.abc import Sequence

from sqlmodel import Session, col, select

from app.core.schemas import EvidenceKind
from app.repositories.base import get_scoped, require_scoped
from app.repositories.models import Case, Evidence


class EvidenceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        workspace_id: str,
        case_id: str,
        kind: EvidenceKind,
        source_name: str,
        sha256: str,
        storage_path: str | None = None,
        content_text: str | None = None,
        size_bytes: int = 0,
    ) -> Evidence:
        """Insert evidence for a case. Raises `NotFound` if the case is not in this workspace."""
        require_scoped(self._session, Case, workspace_id, case_id, "Case")
        evidence = Evidence(
            workspace_id=workspace_id,
            case_id=case_id,
            kind=kind,
            source_name=source_name,
            sha256=sha256,
            storage_path=storage_path,
            content_text=content_text,
            size_bytes=size_bytes,
        )
        self._session.add(evidence)
        self._session.flush()
        return evidence

    def get(self, workspace_id: str, evidence_id: str) -> Evidence | None:
        """Return the evidence row, or None if it is not in this workspace."""
        return get_scoped(self._session, Evidence, workspace_id, evidence_id)

    def list_for_case(self, workspace_id: str, case_id: str) -> Sequence[Evidence]:
        """All evidence of a case in upload order (empty for unknown or foreign cases)."""
        query = (
            select(Evidence)
            .where(Evidence.workspace_id == workspace_id, Evidence.case_id == case_id)
            .order_by(col(Evidence.created_at), col(Evidence.id))
        )
        return list(self._session.exec(query))
