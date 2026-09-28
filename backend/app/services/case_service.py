"""Case intake use cases: create and list cases, add pasted text evidence."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from app.core.errors import NotFound, ValidationFailed
from app.core.hashing import sha256_bytes
from app.core.schemas import EvidenceKind
from app.kg.sqlite_store import SqliteGraphStore
from app.repositories.audit_log import AuditLogRepository
from app.repositories.base import DEFAULT_PAGE_SIZE, Page
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Case, Evidence
from app.services.auth_service import Principal


@dataclass(frozen=True, slots=True)
class CaseSummary:
    """A case plus the counts the Cases list shows."""

    case: Case
    evidence_count: int


class CaseService:
    """Methods commit; every lookup is scoped to the caller's workspace."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._cases = CaseRepository(session)
        self._evidence = EvidenceRepository(session)
        self._audit = AuditLogRepository(session)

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

    def summary(self, workspace_id: str, case_id: str) -> CaseSummary:
        """One case with its evidence count. Raises `NotFound` like `get`."""
        case = self.get(workspace_id, case_id)
        counts = self._cases.evidence_counts(workspace_id, [case.id])
        return CaseSummary(case, counts.get(case.id, 0))

    def list(
        self,
        workspace_id: str,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        cursor: str | None = None,
        stage: str | None = None,
        entity_key: str | None = None,
    ) -> Page[CaseSummary]:
        """Newest cases first, with evidence counts, optionally at one stage or mentioning one
        entity. Raises `ValidationFailed` on a bad cursor."""
        page = self._cases.list(
            workspace_id, limit=limit, cursor=cursor, stage=stage, entity_key=entity_key
        )
        counts = self._cases.evidence_counts(workspace_id, [case.id for case in page.items])
        items = [CaseSummary(case, counts.get(case.id, 0)) for case in page.items]
        return Page(items=items, next_cursor=page.next_cursor)

    def create(
        self, principal: Principal, *, title: str, description: str | None, ip: str | None
    ) -> Case:
        """Create a case in the caller's workspace and audit it."""
        case = self._cases.create(
            workspace_id=principal.workspace_id, title=title, description=description
        )
        self._record("case", case.id, principal, ip)
        self._session.commit()
        return case

    def add_text_evidence(
        self,
        principal: Principal,
        case_id: str,
        *,
        kind: EvidenceKind,
        text: str,
        source_name: str,
        ip: str | None,
    ) -> Evidence:
        """Store pasted text as evidence, hashed (SHA-256 of its UTF-8 bytes) before anything else.

        Raises:
            NotFound: the case is not in the caller's workspace.
            ValidationFailed: the text is blank.
        """
        if not text.strip():
            raise ValidationFailed("Evidence text is empty")
        case = self.get(principal.workspace_id, case_id)
        raw = text.encode("utf-8")
        evidence = self._evidence.create(
            workspace_id=principal.workspace_id,
            case_id=case.id,
            kind=kind,
            source_name=source_name,
            sha256=sha256_bytes(raw),
            content_text=text,
            size_bytes=len(raw),
        )
        self._cases.touch(case)
        self._record("evidence", evidence.id, principal, ip, {"case_id": case.id})
        self._session.commit()
        return evidence

    def list_evidence(self, workspace_id: str, case_id: str) -> Sequence[Evidence]:
        """Evidence of a case in upload order. Raises `NotFound` for unknown or foreign cases."""
        self.get(workspace_id, case_id)
        return self._evidence.list_for_case(workspace_id, case_id)

    def graph(self, workspace_id: str, case_id: str) -> dict[str, Any]:
        """Cytoscape JSON of the case's knowledge graph. Raises `NotFound` like `get`."""
        self.get(workspace_id, case_id)
        # ponytail: always the SQLite store; read through create_graph_store once Neo4j exists.
        return SqliteGraphStore(self._session).case_subgraph(workspace_id, case_id)

    def _record(
        self,
        target_type: str,
        target_id: str,
        principal: Principal,
        ip: str | None,
        detail: dict[str, str] | None = None,
    ) -> None:
        self._audit.record(
            action="create",
            target_type=target_type,
            target_id=target_id,
            workspace_id=principal.workspace_id,
            actor_user_id=principal.user_id,
            ip=ip,
            detail=dict(detail or {}),
        )
