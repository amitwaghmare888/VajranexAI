"""Evidence rows: one per uploaded item, identified by the SHA-256 of its raw bytes."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlmodel import Session, col, func, select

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
        mime_type: str | None = None,
        parent_evidence_id: str | None = None,
        meta: dict[str, Any] | None = None,
        occurred_at: datetime | None = None,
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
            mime_type=mime_type,
            parent_evidence_id=parent_evidence_id,
            meta_json=dict(meta or {}),
            occurred_at=occurred_at,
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

    def find_by_hash(self, workspace_id: str, case_id: str, sha256: str) -> Evidence | None:
        """Top-level evidence of the case with this SHA-256 (duplicate uploads)."""
        query = select(Evidence).where(
            Evidence.workspace_id == workspace_id,
            Evidence.case_id == case_id,
            Evidence.sha256 == sha256,
            col(Evidence.parent_evidence_id).is_(None),
        )
        return self._session.exec(query).first()

    def stored_bytes(self, workspace_id: str, case_id: str) -> int:
        """Total size of the case's stored files (the per-case upload budget)."""
        query = select(func.coalesce(func.sum(Evidence.size_bytes), 0)).where(
            Evidence.workspace_id == workspace_id,
            Evidence.case_id == case_id,
            col(Evidence.storage_path).is_not(None),
        )
        return int(self._session.exec(query).one())

    def children(self, workspace_id: str, parent_id: str) -> Sequence[Evidence]:
        """Evidence derived from `parent_id`, in creation order."""
        query = (
            select(Evidence)
            .where(Evidence.workspace_id == workspace_id, Evidence.parent_evidence_id == parent_id)
            .order_by(col(Evidence.created_at), col(Evidence.id))
        )
        return list(self._session.exec(query))
