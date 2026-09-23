"""Dependency providers. This is the only place where services are wired to infra adapters."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine

from app.core.config import Settings
from app.infra.database import DatabaseProbe
from app.services.health_service import HealthService


def get_settings(request: Request) -> Settings:
    """Settings the running app was created with (lets tests inject their own)."""
    settings: Settings = request.app.state.settings
    return settings


def get_engine(request: Request) -> Engine:
    """Database engine created in the app lifespan."""
    engine: Engine = request.app.state.engine
    return engine


def get_health_service(engine: Annotated[Engine, Depends(get_engine)]) -> HealthService:
    """Build the health service with a real database probe."""
    return HealthService(database=DatabaseProbe(engine))


SettingsDep = Annotated[Settings, Depends(get_settings)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
