"""Response body of `/api/v1/dashboard/summary`."""

from pydantic import BaseModel, ConfigDict

from app.api.v1.dto.common import UtcDatetime
from app.core.schemas import Severity, StageId


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class KpiOut(_Out):
    """`value` now and `previous` as of the start of the period."""

    value: int
    previous: int


class ReusedIdentifierOut(_Out):
    type: str
    # Phones masked, links and domains defanged.
    safe_value: str
    case_count: int
    # Most recently active first.
    case_ids: list[str]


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
    period_days: int
    generated_at: UtcDatetime
    open_cases: KpiOut
    high_risk_cases: KpiOut
    confirmed_claims: KpiOut
    cross_case_links: KpiOut
    total_cases: int
    cases_per_stage: dict[StageId, int]
    reused_identifiers: list[ReusedIdentifierOut]
    recent_cases: list[RecentCaseOut]
    running: list[RunningInvestigationOut]
