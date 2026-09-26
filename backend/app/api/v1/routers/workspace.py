"""`/api/v1/workspace`: the caller's own workspace."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import AuditServiceDep, require_role
from app.api.v1.dto.workspace import AuditEntryOut
from app.services.auth_service import Principal

router = APIRouter(prefix="/workspace", tags=["workspace"])

AdminPrincipal = Annotated[Principal, Depends(require_role("admin"))]


@router.get("/audit-log")
def audit_log(
    principal: AdminPrincipal,
    audit: AuditServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AuditEntryOut]:
    """Most recent audit entries of the workspace, newest first. Admins only."""
    entries = audit.recent(principal.workspace_id, limit=limit)
    return [AuditEntryOut.model_validate(entry, from_attributes=True) for entry in entries]
