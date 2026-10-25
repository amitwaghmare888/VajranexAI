"""Request and response bodies for `/api/v1/workspace`."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.api.v1.dto.common import UtcDatetime
from app.repositories.models import NAME_MAX_LENGTH
from app.services.auth_service import role_of
from app.services.workspace_service import AuditView, Member

Role = Literal["admin", "investigator", "viewer"]


class AuditEntryOut(BaseModel):
    """One audit-log row with the acting member's name and email (null for system events and
    failed sign-ins). `detail_json` is left out: it is for forensic export, not the UI."""

    id: str
    action: str
    target_type: str
    target_id: str | None
    actor_user_id: str | None
    actor_name: str | None
    actor_email: str | None
    ip: str | None
    created_at: UtcDatetime

    @classmethod
    def of(cls, view: AuditView) -> "AuditEntryOut":
        entry = view.entry
        return cls(
            id=entry.id,
            action=entry.action,
            target_type=entry.target_type,
            target_id=entry.target_id,
            actor_user_id=entry.actor_user_id,
            actor_name=view.actor_name,
            actor_email=view.actor_email,
            ip=entry.ip,
            created_at=entry.created_at,
        )


class AuditPageOut(BaseModel):
    items: list[AuditEntryOut]
    next_cursor: str | None


class WorkspaceRenameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH)
    ]


class WorkspaceNameOut(BaseModel):
    id: str
    name: str


class MemberOut(BaseModel):
    id: str
    name: str
    email: str
    role: Role
    is_active: bool
    joined_at: UtcDatetime
    last_active_at: UtcDatetime | None  # last sign-in or session refresh

    @classmethod
    def of(cls, member: Member) -> "MemberOut":
        user = member.user
        return cls(
            id=user.id,
            name=user.name,
            email=user.email,
            role=role_of(user),
            is_active=user.is_active,
            joined_at=user.created_at,
            last_active_at=member.last_active_at,
        )


class MemberUpdateIn(BaseModel):
    """Change the role, the active state, or both (admins only; never your own account)."""

    model_config = ConfigDict(extra="forbid")

    role: Role | None = None
    is_active: bool | None = None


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
