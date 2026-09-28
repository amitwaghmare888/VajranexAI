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
    period: Annotated[DashboardRange, Query(alias="range")] = "30d",
) -> DashboardSummaryOut:
    """KPIs over the last 7, 30 or 90 days (value, change over the period, sparkline series),
    cases per current stage and the most reused identifiers among cases active in the period,
    recent cases and running investigations (cached for 10 s per range)."""
    return DashboardSummaryOut.model_validate(dashboard.summary(principal.workspace_id, period))
