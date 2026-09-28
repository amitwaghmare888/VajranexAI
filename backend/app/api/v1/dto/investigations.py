"""Response bodies for investigation runs and their events."""

from typing import Any, Literal

from pydantic import BaseModel

from app.api.v1.dto.common import UtcDatetime
from app.core.schemas import StageId


class InvestigationRunOut(BaseModel):
    id: str
    case_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    current_node: str | None
    error: str | None
    created_at: UtcDatetime
    started_at: UtcDatetime | None
    finished_at: UtcDatetime | None


class StageReached(BaseModel):
    """The stage classification, sent before the report so the lifecycle track can fill in."""

    current: StageId | None
    reached: list[StageId]


class InvestigationEventOut(BaseModel):
    """One progress event; also the JSON payload of each SSE `data:` line."""

    seq: int
    node: str
    status: Literal["started", "succeeded", "failed", "skipped", "info", "progress"]
    message: str
    # Set on a node's (or the run's) final event: how long it took, in milliseconds.
    duration_ms: int | None = None
    # On "progress" events of steps that count items (e.g. evidence 2 of 3).
    done: int | None = None
    total: int | None = None
    # On classify_stage's final event.
    stage: StageReached | None = None
    created_at: UtcDatetime

    @classmethod
    def of(cls, event: Any) -> "InvestigationEventOut":
        """From a stored event: its columns plus the structured extras in `data_json`."""
        columns = ("seq", "node", "status", "message", "duration_ms", "created_at")
        return cls.model_validate(
            {**{name: getattr(event, name) for name in columns}, **(event.data_json or {})}
        )
