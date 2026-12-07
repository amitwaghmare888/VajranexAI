"""Response body of `/api/v1/dashboard/summary`."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.api.v1.dto.common import UtcDatetime
from app.core.schemas import Severity, StageId

DashboardRange = Literal["7d", "30d", "90d", "all"]


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class KpiOut(_Out):
    """`value` now, `previous` at the start of the period (`delta` = value - previous) and
    `series` for the sparkline: the value at the end of each day (every 3 days for 90d),
    oldest first, at most 30 points; the last point is `value`."""

    value: int
    previous: int
    delta: int
    series: list[int]


class ReusedIdentifierOut(_Out):
    # Entity key ("Phone:+919876543210"), for filtering cases by identifier.
    key: str
    type: str
    # Phones masked, links and domains defanged.
    safe_value: str
    # As found in the evidence, for copying.
    value: str
    case_count: int


class RecentCaseOut(_Out):
    id: str
    reference: str
    title: str
    risk_level: Severity | None
    current_stage: StageId | None
    evidence_count: int
    last_activity: UtcDatetime


class RunningInvestigationOut(_Out):
    run_id: str
    case_id: str
    reference: str
    title: str
    status: str
    current_node: str | None
    started_at: UtcDatetime | None


class DashboardSummaryOut(_Out):
    period: DashboardRange
    period_days: int
    generated_at: UtcDatetime
    open_cases: KpiOut
    high_risk_cases: KpiOut
    confirmed_claims: KpiOut
    cross_case_links: KpiOut
    # Whole workspace (zero means the workspace has no cases at all).
    total_cases: int
    # Cases active (updated) in the period, per current stage.
    cases_per_stage: dict[StageId, int]
    # Identifiers shared by two or more cases active in the period, most shared first.
    reused_identifiers: list[ReusedIdentifierOut]
    recent_cases: list[RecentCaseOut]
    running: list[RunningInvestigationOut]
