"""`/api/v1/dashboard`: the workspace overview."""

from fastapi import APIRouter

from app.api.deps import CurrentPrincipal, DashboardServiceDep
from app.api.v1.dto.dashboard import DashboardSummaryOut

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(
    principal: CurrentPrincipal, dashboard: DashboardServiceDep
) -> DashboardSummaryOut:
    """KPIs with their value at the start of the last 30 days, cases per current stage, the
    most reused identifiers, recent cases and running investigations (cached for 10 s)."""
    return DashboardSummaryOut.model_validate(dashboard.summary(principal.workspace_id))
