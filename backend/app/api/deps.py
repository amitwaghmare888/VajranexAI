"""Dependency providers. This is the only place where services are wired to infra adapters."""

import functools
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine
from sqlmodel import Session

from app.api.cookies import ACCESS_COOKIE
from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import PermissionDenied
from app.core.security import CsrfTokens, PasswordHasher, TokenCodec
from app.decide.service import DecisionService
from app.infra.database import DatabaseProbe
from app.infra.isolated import run_parser
from app.infra.llm import LlmClient
from app.infra.llm_probe import LlmGatewayProbe
from app.infra.rate_limit import SlidingWindowRateLimiter
from app.infra.storage import EvidenceStore
from app.repositories.models import Role
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService, Principal
from app.services.campaign_service import CampaignService
from app.services.case_service import CaseService
from app.services.claims_service import ClaimsService
from app.services.dashboard_service import DashboardService, SummaryCache
from app.services.entity_service import EntityService
from app.services.evaluation_service import EvaluationService
from app.services.evidence_service import EvidenceService, UploadLimits
from app.services.graph_service import GraphService
from app.services.health_service import HealthService
from app.services.integrations_service import IntegrationsService
from app.services.investigation_service import InvestigationService
from app.services.investigation_worker import InvestigationWorker
from app.services.notification_service import NotificationService
from app.services.quick_check_service import QuickCheckService
from app.services.telecom_simulation_service import TelecomSimulationService
from app.services.timeline_service import TimelineService
from app.services.token_service import TokenPolicy, TokenService
from app.services.watchlist_service import WatchlistService
from app.services.workspace_service import WorkspaceService


def get_settings(request: Request) -> Settings:
    """Settings the running app was created with (lets tests inject their own)."""
    settings: Settings = request.app.state.settings
    return settings


def get_engine(request: Request) -> Engine:
    """Database engine created in the app lifespan."""
    engine: Engine = request.app.state.engine
    return engine


def get_clock(request: Request) -> Clock:
    """Wall clock (a fake in tests)."""
    clock: Clock = request.app.state.clock
    return clock


def get_session(engine: Annotated[Engine, Depends(get_engine)]) -> Iterator[Session]:
    """One database session per request. Services commit; anything uncommitted is rolled back."""
    with Session(engine, expire_on_commit=False) as session:
        yield session


def get_client_ip(request: Request) -> str | None:
    """Peer address of the connection. Proxy headers are not trusted (no proxy is configured)."""
    return request.client.host if request.client else None


def get_csrf_tokens(request: Request) -> CsrfTokens:
    """CSRF token signer shared with the CSRF middleware."""
    csrf: CsrfTokens = request.app.state.csrf_tokens
    return csrf


def get_llm_client(request: Request) -> LlmClient:
    """Process-wide OmniRoute client (created in the lifespan; disabled in offline mode)."""
    llm: LlmClient = request.app.state.llm_client
    return llm


def get_decision_service(request: Request) -> DecisionService:
    """Process-wide decision layer (rules, Laya or LLM, chosen by DECIDE_BACKEND)."""
    decisions: DecisionService = request.app.state.decision_service
    return decisions


def get_health_service(
    request: Request, engine: Annotated[Engine, Depends(get_engine)]
) -> HealthService:
    """Build the health service with the database probe and the optional dependency checks."""
    probe: LlmGatewayProbe = request.app.state.llm_probe
    decisions: DecisionService = request.app.state.decision_service
    return HealthService(
        database=DatabaseProbe(engine),
        llm_gateway=probe,
        decision=decisions.status,
        ocr=request.app.state.ocr_engine,
        migrations=request.app.state.migrations,
    )


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]
ClientIpDep = Annotated[str | None, Depends(get_client_ip)]
CsrfTokensDep = Annotated[CsrfTokens, Depends(get_csrf_tokens)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
LlmClientDep = Annotated[LlmClient, Depends(get_llm_client)]
DecisionServiceDep = Annotated[DecisionService, Depends(get_decision_service)]


def get_token_service(
    request: Request, session: SessionDep, settings: SettingsDep, clock: ClockDep
) -> TokenService:
    """Token issuing and rotation with the lifetimes from settings."""
    codec: TokenCodec = request.app.state.token_codec
    policy = TokenPolicy(
        access_ttl=timedelta(minutes=settings.access_token_ttl_minutes),
        refresh_ttl=timedelta(days=settings.refresh_token_ttl_days),
        reuse_grace=timedelta(seconds=settings.refresh_reuse_grace_seconds),
    )
    return TokenService(session, codec=codec, policy=policy, clock=clock)


def get_auth_service(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> AuthService:
    """Auth use cases with the process-wide hasher and rate limiters."""
    hasher: PasswordHasher = request.app.state.password_hasher
    login_limiter: SlidingWindowRateLimiter = request.app.state.login_limiter
    signup_limiter: SlidingWindowRateLimiter = request.app.state.signup_limiter
    return AuthService(
        session,
        hasher=hasher,
        tokens=tokens,
        login_limiter=login_limiter,
        signup_limiter=signup_limiter,
        signup_enabled=settings.signup_enabled,
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_current_principal(request: Request, auth: AuthServiceDep) -> Principal:
    """The signed-in caller, from the access-token cookie.

    Raises:
        AuthenticationRequired: (401) no valid session.
    """
    return auth.authenticate(request.cookies.get(ACCESS_COOKIE))


CurrentPrincipal = Annotated[Principal, Depends(get_current_principal)]


def require_role(*allowed: Role) -> Callable[[Principal], Principal]:
    """Build a dependency that admits only callers whose role is in `allowed`.

    Raises:
        PermissionDenied: (403) the caller is signed in but lacks the role.
    """

    def dependency(principal: CurrentPrincipal) -> Principal:
        if principal.role not in allowed:
            raise PermissionDenied("Your role does not allow this action.")
        return principal

    return dependency


def get_audit_service(session: SessionDep) -> AuditService:
    return AuditService(session)


def get_case_service(session: SessionDep) -> CaseService:
    return CaseService(session)


AuditServiceDep = Annotated[AuditService, Depends(get_audit_service)]
CaseServiceDep = Annotated[CaseService, Depends(get_case_service)]


def get_workspace_service(session: SessionDep) -> WorkspaceService:
    return WorkspaceService(session)


WorkspaceServiceDep = Annotated[WorkspaceService, Depends(get_workspace_service)]


def get_graph_service(session: SessionDep) -> GraphService:
    return GraphService(session)


GraphServiceDep = Annotated[GraphService, Depends(get_graph_service)]


def get_entity_service(session: SessionDep) -> EntityService:
    return EntityService(session)


EntityServiceDep = Annotated[EntityService, Depends(get_entity_service)]


def get_watchlist_service(session: SessionDep) -> WatchlistService:
    return WatchlistService(session)


WatchlistServiceDep = Annotated[WatchlistService, Depends(get_watchlist_service)]


def get_notification_service(session: SessionDep) -> NotificationService:
    return NotificationService(session)


NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]


def get_campaign_service(session: SessionDep) -> CampaignService:
    return CampaignService(session)


CampaignServiceDep = Annotated[CampaignService, Depends(get_campaign_service)]


def get_worker(request: Request) -> InvestigationWorker:
    """Background investigation worker started in the lifespan."""
    worker: InvestigationWorker = request.app.state.worker
    return worker


WorkerDep = Annotated[InvestigationWorker, Depends(get_worker)]


def get_investigation_service(
    request: Request, session: SessionDep, worker: WorkerDep, settings: SettingsDep
) -> InvestigationService:
    return InvestigationService(
        session,
        worker,
        request.app.state.migrations,
        stall_seconds=settings.investigation_stall_seconds,
    )


InvestigationServiceDep = Annotated[InvestigationService, Depends(get_investigation_service)]


def get_dashboard_service(
    request: Request, session: SessionDep, clock: ClockDep
) -> DashboardService:
    cache: SummaryCache = request.app.state.dashboard_cache
    return DashboardService(session, clock, cache)


DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]


def get_evaluation_service(settings: SettingsDep) -> EvaluationService:
    return EvaluationService(settings.eval_results_dir)


EvaluationServiceDep = Annotated[EvaluationService, Depends(get_evaluation_service)]


def get_evidence_service(
    request: Request, session: SessionDep, settings: SettingsDep
) -> EvidenceService:
    store: EvidenceStore = request.app.state.evidence_store
    limits = UploadLimits(
        max_file_bytes=settings.max_upload_mb * 1024 * 1024,
        max_case_bytes=settings.max_case_upload_mb * 1024 * 1024,
        chat_utc_offset_minutes=settings.chat_utc_offset_minutes,
    )
    parse = functools.partial(run_parser, timeout=settings.parser_timeout_seconds)
    return EvidenceService(session, store, limits, parse, ocr=request.app.state.ocr_engine)


EvidenceServiceDep = Annotated[EvidenceService, Depends(get_evidence_service)]


def get_timeline_service(session: SessionDep) -> TimelineService:
    return TimelineService(session)


TimelineServiceDep = Annotated[TimelineService, Depends(get_timeline_service)]


def get_telecom_simulation_service(
    session: SessionDep, clock: ClockDep
) -> TelecomSimulationService:
    return TelecomSimulationService(session, clock)


def get_claims_service(session: SessionDep) -> ClaimsService:
    return ClaimsService(session)


ClaimsServiceDep = Annotated[ClaimsService, Depends(get_claims_service)]


def get_integrations_service(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    health: Annotated[HealthService, Depends(get_health_service)],
) -> IntegrationsService:
    return IntegrationsService(session, settings, request.app.state.threat_intel, health)


IntegrationsServiceDep = Annotated[IntegrationsService, Depends(get_integrations_service)]


TelecomSimulationServiceDep = Annotated[
    TelecomSimulationService, Depends(get_telecom_simulation_service)
]


def get_quick_check_service(
    request: Request, session: SessionDep, settings: SettingsDep
) -> QuickCheckService:
    """Quick Check with the worker's pipeline and the per-user limiter from the app state."""
    limiter: SlidingWindowRateLimiter = request.app.state.quick_check_limiter
    return QuickCheckService(
        session,
        request.app.state.pipeline,
        limiter,
        max_chars=settings.quick_check_max_chars,
    )


QuickCheckServiceDep = Annotated[QuickCheckService, Depends(get_quick_check_service)]
