"""`/api/v1/cases`. Read-only until the Sprint 1 case intake lands."""

from fastapi import APIRouter

from app.api.deps import CaseServiceDep, CurrentPrincipal
from app.api.v1.dto.cases import CaseOut

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("/{case_id}")
def get_case(case_id: str, principal: CurrentPrincipal, cases: CaseServiceDep) -> CaseOut:
    """One case of the caller's workspace; 404 for unknown ids and other workspaces' cases."""
    case = cases.get(principal.workspace_id, case_id)
    return CaseOut(id=case.id, title=case.title, status=case.status, created_at=case.created_at)
