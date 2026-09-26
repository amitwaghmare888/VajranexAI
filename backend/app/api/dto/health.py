"""Response models for the operational health endpoints."""

from typing import Literal

from pydantic import BaseModel


class LiveResponse(BaseModel):
    """Liveness: the process is running."""

    status: Literal["ok"]


class ComponentCheckOut(BaseModel):
    """Result of one dependency check.

    `optional` is set (true) on checks that never affect readiness: the LLM gateway and the
    decision model, which may be `disabled` (offline mode) or `unavailable`.
    """

    status: Literal["ok", "fail", "disabled", "unavailable"]
    detail: str | None = None
    optional: bool | None = None


class ReadyResponse(BaseModel):
    """Readiness: whether every required dependency is reachable (optional ones are listed too)."""

    status: Literal["ready", "not_ready"]
    checks: dict[str, ComponentCheckOut]
