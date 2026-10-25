"""`/api/v1/workspace`: the caller's own workspace."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    ClientIpDep,
    CurrentPrincipal,
    IntegrationsServiceDep,
    WorkspaceServiceDep,
    require_role,
)
from app.api.v1.dto.workspace import (
    AuditEntryOut,
    AuditPageOut,
    ComponentOut,
    IntegrationsOut,
    MemberOut,
    MemberUpdateIn,
    OfflineModeIn,
    OfflineModeOut,
    ThreatIntelSourceOut,
    WorkspaceNameOut,
    WorkspaceRenameIn,
)
from app.services.auth_service import Principal

router = APIRouter(prefix="/workspace", tags=["workspace"])

AdminPrincipal = Annotated[Principal, Depends(require_role("admin"))]


@router.get("/audit-log")
def audit_log(
    principal: AdminPrincipal,
    workspace: WorkspaceServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
    action: Annotated[str | None, Query(max_length=32)] = None,
    actor: Annotated[str | None, Query(max_length=36, description="Acting user id")] = None,
) -> AuditPageOut:
    """Audit entries of the workspace, newest first, read-only; filter by `action` and by
    `actor` (a member id). Pass `next_cursor` for the next page. Admins only."""
    page = workspace.audit_log(
        principal.workspace_id, limit=limit, cursor=cursor, action=action, actor_user_id=actor
    )
    return AuditPageOut(
        items=[AuditEntryOut.of(view) for view in page.items], next_cursor=page.next_cursor
    )


@router.patch("")
def rename_workspace(
    body: WorkspaceRenameIn,
    principal: AdminPrincipal,
    workspace: WorkspaceServiceDep,
    ip: ClientIpDep,
) -> WorkspaceNameOut:
    """Rename the workspace. Admins only; audited."""
    renamed = workspace.rename(principal, body.name, ip)
    return WorkspaceNameOut(id=renamed.id, name=renamed.name)


@router.get("/members")
def list_members(principal: CurrentPrincipal, workspace: WorkspaceServiceDep) -> list[MemberOut]:
    """Members of the workspace (name, email, role, joined, last active), oldest first."""
    return [MemberOut.of(member) for member in workspace.members(principal.workspace_id)]


@router.patch("/members/{user_id}")
def update_member(
    user_id: str,
    body: MemberUpdateIn,
    principal: AdminPrincipal,
    workspace: WorkspaceServiceDep,
    ip: ClientIpDep,
) -> MemberOut:
    """Change a member's role or deactivate / reactivate them. Admins only, never their own
    account, never the last active admin; each change audited. Deactivating ends the member's
    sessions at once."""
    member = workspace.update_member(
        principal, user_id, role=body.role, active=body.is_active, ip=ip
    )
    return MemberOut.of(member)


@router.get("/integrations")
async def integrations(
    principal: CurrentPrincipal, service: IntegrationsServiceDep
) -> IntegrationsOut:
    """Threat-intelligence sources (configured or not, never a key; mode; circuit; usage
    against the budget; cache hits; failures), the AI gateway, the decision model and the
    workspace's offline mode."""
    view = await service.overview(principal)
    return IntegrationsOut(
        offline_mode=view.offline_mode,
        threat_intel=[
            ThreatIntelSourceOut(
                source=s.status.source,
                label=s.label,
                configured=s.status.configured,
                mode=s.mode,
                circuit="open" if s.status.circuit_open else "closed",
                used=s.status.used,
                budget=s.status.budget,
                budget_period=s.status.budget_period,
                over_budget=s.status.over_budget,
                cache_hits=s.status.cache_hits,
                failures=s.status.failures,
            )
            for s in view.sources
        ],
        ai_gateway=ComponentOut(status=view.gateway.status, detail=view.gateway.detail),
        ai_gateway_endpoint=view.gateway_endpoint,
        decision_model=ComponentOut(status=view.decision.status, detail=view.decision.detail),
        decision_backend_configured=view.decision_configured,
        decision_backend_active=view.decision_active,
    )


@router.put("/offline-mode")
def set_offline_mode(
    body: OfflineModeIn,
    principal: AdminPrincipal,
    service: IntegrationsServiceDep,
    ip: ClientIpDep,
) -> OfflineModeOut:
    """Turn offline mode on or off for the workspace: every later run makes no external
    calls (threat intelligence, LLM). Admins only; audited."""
    return OfflineModeOut(offline_mode=service.set_offline_mode(principal, body.enabled, ip))
