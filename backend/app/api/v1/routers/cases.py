"""`/api/v1/cases`: case intake and pasted text evidence."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import (
    CaseServiceDep,
    ClientIpDep,
    CurrentPrincipal,
    TimelineServiceDep,
    require_role,
)
from app.api.v1.dto.cases import (
    CaseCreateIn,
    CaseGraphOut,
    CaseOut,
    CasePageOut,
    EvidenceCreateIn,
    EvidenceOut,
)
from app.api.v1.dto.timeline import TimelineItemOut
from app.core.schemas import StageId
from app.services.auth_service import Principal

router = APIRouter(prefix="/cases", tags=["cases"])

# Longest entity key the graph stores (KgNode.key).
ENTITY_KEY_MAX_LENGTH = 600

# Viewers are read-only.
Editor = Annotated[Principal, Depends(require_role("admin", "investigator"))]


@router.get("")
def list_cases(
    principal: CurrentPrincipal,
    cases: CaseServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
    stage: StageId | None = None,
    entity: Annotated[str | None, Query(max_length=ENTITY_KEY_MAX_LENGTH)] = None,
) -> CasePageOut:
    """Cases of the caller's workspace, newest first. Pass `next_cursor` to get the next page.
    `stage` keeps cases at that current stage; `entity` (an entity key such as
    "Phone:+919876543210") keeps cases whose evidence mentions it."""
    page = cases.list(
        principal.workspace_id, limit=limit, cursor=cursor, stage=stage, entity_key=entity
    )
    return CasePageOut(items=[CaseOut.of(s) for s in page.items], next_cursor=page.next_cursor)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_case(
    body: CaseCreateIn, principal: Editor, cases: CaseServiceDep, ip: ClientIpDep
) -> CaseOut:
    """Create a case (admins and investigators)."""
    case = cases.create(principal, title=body.title, description=body.description, ip=ip)
    return CaseOut.of(cases.summary(principal.workspace_id, case.id))


@router.get("/{case_id}")
def get_case(case_id: str, principal: CurrentPrincipal, cases: CaseServiceDep) -> CaseOut:
    """One case of the caller's workspace; 404 for unknown ids and other workspaces' cases."""
    return CaseOut.of(cases.summary(principal.workspace_id, case_id))


@router.get("/{case_id}/evidence")
def list_evidence(
    case_id: str, principal: CurrentPrincipal, cases: CaseServiceDep
) -> list[EvidenceOut]:
    """Evidence of a case in upload order (metadata and hash, not the content)."""
    items = cases.list_evidence(principal.workspace_id, case_id)
    return [EvidenceOut.of(item) for item in items]


@router.post("/{case_id}/evidence", status_code=status.HTTP_201_CREATED)
def add_evidence(
    case_id: str,
    body: EvidenceCreateIn,
    principal: Editor,
    cases: CaseServiceDep,
    ip: ClientIpDep,
) -> EvidenceOut:
    """Add pasted text (a message or a chat) to a case. The SHA-256 is of its UTF-8 bytes."""
    evidence = cases.add_text_evidence(
        principal, case_id, kind=body.kind, text=body.text, source_name=body.source_name, ip=ip
    )
    return EvidenceOut.of(evidence)


@router.get("/{case_id}/graph")
def case_graph(case_id: str, principal: CurrentPrincipal, cases: CaseServiceDep) -> CaseGraphOut:
    """Knowledge graph of the case as Cytoscape JSON (nodes and edges `data` objects)."""
    return CaseGraphOut.model_validate(cases.graph(principal.workspace_id, case_id))


@router.get("/{case_id}/timeline")
def case_timeline(
    case_id: str, principal: CurrentPrincipal, timeline: TimelineServiceDep
) -> list[TimelineItemOut]:
    """Evidence in the order it happened (message time, document date, else upload time), each
    with the fraud stages its text points at."""
    items = timeline.timeline(principal.workspace_id, case_id)
    return [TimelineItemOut.model_validate(item) for item in items]
