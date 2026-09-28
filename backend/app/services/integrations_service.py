"""Settings > Integrations and Usage, and the workspace's offline mode.

Shows whether each threat-intelligence source is configured (never its key), its mode,
circuit, usage against its budget, cache hits and failures, plus the AI gateway and decision
model readiness. Offline mode is a workspace setting read by every run (`allow_external`).
"""

from dataclasses import dataclass
from urllib.parse import urlsplit

from sqlmodel import Session

from app.core.config import Settings
from app.core.errors import NotFound
from app.infra.threat_intel import SOURCE_LABELS, SourceStatus, ThreatIntelService
from app.infra.threat_intel.types import SourceMode
from app.repositories.audit_log import AuditLogRepository
from app.repositories.workspaces import WorkspaceRepository
from app.services.auth_service import Principal
from app.services.health_service import ComponentCheck, HealthService


@dataclass(frozen=True, slots=True)
class SourceView:
    status: SourceStatus
    label: str
    mode: SourceMode  # "disabled" when the server has it off or this workspace is offline


@dataclass(frozen=True, slots=True)
class Integrations:
    offline_mode: bool
    sources: list[SourceView]
    gateway: ComponentCheck
    gateway_endpoint: str  # host and port only
    decision: ComponentCheck
    decision_configured: str
    decision_active: str


class IntegrationsService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        threat_intel: ThreatIntelService,
        health: HealthService,
    ) -> None:
        self._session = session
        self._settings = settings
        self._threat_intel = threat_intel
        self._health = health
        self._workspaces = WorkspaceRepository(session)
        self._audit = AuditLogRepository(session)

    async def overview(self, principal: Principal) -> Integrations:
        """Status of every integration for the caller's workspace."""
        offline = self._offline(principal.workspace_id)
        readiness = await self._health.readiness()
        unknown = ComponentCheck("unavailable", "not checked", optional=True)
        decision = self._health.decision_status
        return Integrations(
            offline_mode=offline,
            sources=[
                SourceView(s, SOURCE_LABELS[s.source], "disabled" if offline else s.mode)
                for s in self._threat_intel.status()
            ],
            gateway=readiness.checks.get("llm_gateway", unknown),
            gateway_endpoint=urlsplit(self._settings.llm_base_url).netloc,
            decision=readiness.checks.get("decision_model", unknown),
            decision_configured=decision.configured if decision else "rules",
            decision_active=decision.active if decision else "rules",
        )

    def set_offline_mode(self, principal: Principal, enabled: bool, ip: str | None) -> bool:
        """Turn the workspace's offline mode on or off (audited). Admins only (router).

        Raises:
            NotFound: the workspace no longer exists.
        """
        workspace = self._workspaces.get(principal.workspace_id)
        if workspace is None:
            raise NotFound("Workspace not found")
        if workspace.offline_mode != enabled:
            workspace.offline_mode = enabled
            self._session.add(workspace)
            self._audit.record(
                action="update",
                target_type="workspace",
                target_id=workspace.id,
                workspace_id=workspace.id,
                actor_user_id=principal.user_id,
                ip=ip,
                detail={"offline_mode": enabled},
            )
            self._session.commit()
        return workspace.offline_mode

    def _offline(self, workspace_id: str) -> bool:
        workspace = self._workspaces.get(workspace_id)
        return bool(workspace and workspace.offline_mode)
