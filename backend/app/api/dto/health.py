"""Response models for the operational health endpoints."""

from typing import Literal

from pydantic import BaseModel


class LiveResponse(BaseModel):
    """Liveness: the process is running."""

    status: Literal["ok"]


class ComponentCheckOut(BaseModel):
    """Result of one dependency check."""

    status: Literal["ok", "fail"]
    detail: str | None = None


class ReadyResponse(BaseModel):
    """Readiness: whether every required dependency is reachable."""

    status: Literal["ready", "not_ready"]
    checks: dict[str, ComponentCheckOut]
