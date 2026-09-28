"""Request and response bodies for `/api/v1/workspace`."""

from typing import Literal

from pydantic import BaseModel

from app.api.v1.dto.common import UtcDatetime


class AuditEntryOut(BaseModel):
    """One audit-log row. `detail_json` is left out: it is for forensic export, not the UI."""

    id: str
    action: str
    target_type: str
    target_id: str | None
    actor_user_id: str | None
    ip: str | None
    created_at: UtcDatetime


class OfflineModeIn(BaseModel):
    enabled: bool


class OfflineModeOut(BaseModel):
    offline_mode: bool


class ThreatIntelSourceOut(BaseModel):
    """One source. Whether a key is configured, never the key."""

    source: str
    label: str
    configured: bool
    mode: Literal["live", "fixtures", "disabled"]
    circuit: Literal["closed", "open"]
    used: int  # live calls this period (sources sharing a budget count together)
    budget: int
    budget_period: Literal["day", "month"]
    over_budget: bool  # lookups stop at 90 % of the budget
    cache_hits: int
    failures: int


class ComponentOut(BaseModel):
    status: Literal["ok", "fail", "disabled", "unavailable"]
    detail: str | None


class IntegrationsOut(BaseModel):
    offline_mode: bool
    threat_intel: list[ThreatIntelSourceOut]
    ai_gateway: ComponentOut
    ai_gateway_endpoint: str
    decision_model: ComponentOut
    decision_backend_configured: str
    decision_backend_active: str
