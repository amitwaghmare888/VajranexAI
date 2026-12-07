"""FastAPI application factory.

Run with: `uvicorn app.main:create_app --factory` (see the justfile `backend` recipe).
"""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.cookies import CSRF_HEADER
from app.api.middleware import REQUEST_ID_HEADER, CsrfMiddleware, RequestContextMiddleware
from app.api.problem import install_exception_handlers
from app.api.routers.health import router as health_router
from app.api.v1 import api_router
from app.core.clock import Clock, system_clock
from app.core.config import Settings, get_settings, is_serverless
from app.core.logging import configure_logging
from app.core.security import CsrfTokens, PasswordHasher, TokenCodec
from app.decide.service import create_decision_service
from app.infra.cache import ResponseCache
from app.infra.database import create_db_engine
from app.infra.llm import LlmClient, LlmConfig
from app.infra.llm_probe import LlmGatewayProbe
from app.infra.migrations import MigrationCheck
from app.infra.rate_limit import SlidingWindowRateLimiter
from app.infra.storage import EvidenceStore
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.build import PipelineDeps, build_pipeline
from app.orchestrator.contracts import Pipeline
from app.services.bootstrap_service import bootstrap_database
from app.services.dashboard_service import SummaryCache
from app.services.investigation_worker import InvestigationWorker
from app.tools.ocr import find_engine

logger = structlog.get_logger(__name__)

# The dashboard polls; a summary may be this old.
DASHBOARD_CACHE_SECONDS = 10.0


def create_app(
    settings: Settings | None = None,
    clock: Clock = system_clock,
    pipeline: Pipeline | None = None,
) -> FastAPI:
    """Build a configured FastAPI app.

    Args:
        settings: Explicit settings (tests); defaults to values from the environment and `.env`.
        clock: Wall clock for token expiry and rate limits (tests pass a controllable fake).
        pipeline: Investigation pipeline override (tests); defaults to the full pipeline.

    Returns:
        The application with middleware, error handlers and routers installed. Infra clients
        are created in the lifespan and stored on `app.state`.
    """
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(settings.database_url)
        app.state.engine = engine
        auto_bootstrap = is_serverless() or os.environ.get("AUTO_BOOTSTRAP_DB", "").lower() in {
            "1",
            "true",
            "yes",
        }
        if auto_bootstrap:
            bootstrap_database(engine, settings)
        migrations = MigrationCheck(engine)
        app.state.migrations = migrations
        if (problem := migrations.problem()) is not None:
            logger.warning("database_not_migrated", detail=problem)
        cache = ResponseCache(engine)
        llm_config = LlmConfig.from_settings(settings)
        llm = LlmClient(llm_config, cache=cache)
        app.state.llm_client = llm
        app.state.llm_probe = LlmGatewayProbe(llm_config)
        # Loads Laya only when DECIDE_BACKEND=laya; any failure leaves the rules backend in place.
        decisions = await create_decision_service(settings, llm, cache)
        # Optional sources; missing keys and quota limits degrade to "unknown", never fail.
        threat_intel = ThreatIntelService(settings, engine)
        app.state.threat_intel = threat_intel
        app.state.decision_service = decisions
        # One pipeline for investigations and Quick Check, so both give the same answer.
        app.state.pipeline = pipeline or build_pipeline(
            PipelineDeps(
                settings=settings,
                llm=llm,
                decisions=decisions,
                store=app.state.evidence_store,
                ocr=app.state.ocr_engine,
                threat_intel=threat_intel,
            ),
            node_timeout_seconds=settings.investigation_node_timeout_seconds,
        )
        worker = InvestigationWorker(
            engine,
            app.state.pipeline,
            concurrency=settings.investigation_concurrency,
            run_timeout_seconds=settings.investigation_timeout_seconds,
        )
        worker.recover_orphans()
        worker.start()
        app.state.worker = worker
        logger.info(
            "startup",
            env=settings.app_env,
            version=__version__,
            llm_enabled=settings.llm_enabled,
            decide_backend=app.state.decision_service.status.active,
        )
        try:
            yield
        finally:
            await worker.stop()
            await llm.aclose()
            await threat_intel.aclose()
            engine.dispose()
            logger.info("shutdown")

    app = FastAPI(
        title="VAJRANEX AI API",
        version=__version__,
        lifespan=lifespan,
    )
    _install_auth_state(app, settings, clock)
    app.state.dashboard_cache = SummaryCache(ttl_seconds=DASHBOARD_CACHE_SECONDS)
    app.state.evidence_store = EvidenceStore(settings.upload_dir)
    # Local OCR (Tesseract); None when not installed: OCR is then reported unavailable.
    app.state.ocr_engine = find_engine(settings.tesseract_cmd)

    # Starlette runs the last-added middleware first: CORS -> request context -> CSRF -> routes.
    app.add_middleware(CsrfMiddleware, csrf=app.state.csrf_tokens)
    app.add_middleware(RequestContextMiddleware)
    allowed_origins = list(dict.fromkeys([*settings.cors_origins, *settings.trusted_origins]))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", REQUEST_ID_HEADER, CSRF_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )
    install_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_router)
    return app


def _install_auth_state(app: FastAPI, settings: Settings, clock: Clock) -> None:
    """Process-wide auth components, shared by every request of this app instance."""
    secret = settings.jwt_secret.get_secret_value()
    window = settings.login_rate_limit_window_seconds
    attempts = settings.login_rate_limit_attempts
    app.state.settings = settings
    app.state.clock = clock
    app.state.token_codec = TokenCodec(secret)
    app.state.csrf_tokens = CsrfTokens(secret)
    app.state.password_hasher = PasswordHasher()
    app.state.login_limiter = SlidingWindowRateLimiter(
        limit=attempts, window_seconds=window, clock=clock
    )
    app.state.signup_limiter = SlidingWindowRateLimiter(
        limit=attempts, window_seconds=window, clock=clock
    )
    app.state.quick_check_limiter = SlidingWindowRateLimiter(
        limit=settings.quick_check_rate_limit_attempts,
        window_seconds=settings.quick_check_rate_limit_window_seconds,
        clock=clock,
    )
