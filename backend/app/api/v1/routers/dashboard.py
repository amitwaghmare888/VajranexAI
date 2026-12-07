"""`/api/v1/dashboard`: the workspace overview."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentPrincipal, DashboardServiceDep
from app.api.v1.dto.dashboard import DashboardRange, DashboardSummaryOut

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(
    principal: CurrentPrincipal,
    dashboard: DashboardServiceDep,
    period: Annotated[DashboardRange, Query(alias="range")] = "all",
) -> DashboardSummaryOut:
    """KPIs over the requested window (all time, 7, 30 or 90 days), synchronized stage
    distribution, most reused identifiers, recent cases and running investigations."""
    return DashboardSummaryOut.model_validate(dashboard.summary(principal.workspace_id, period))
