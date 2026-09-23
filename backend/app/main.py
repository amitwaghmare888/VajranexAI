"""FastAPI application factory.

Run with: `uvicorn app.main:create_app --factory` (see the justfile `backend` recipe).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.api.problem import install_exception_handlers
from app.api.routers.health import router as health_router
from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.infra.database import create_db_engine

logger = structlog.get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a configured FastAPI app.

    Args:
        settings: Explicit settings (tests); defaults to values from the environment and `.env`.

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
        logger.info("startup", env=settings.app_env, version=__version__)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("shutdown")

    app = FastAPI(
        title="VAJRANEX AI API",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )
    install_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_router)
    return app
