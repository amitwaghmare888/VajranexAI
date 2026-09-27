"""Response bodies for investigation runs and their events."""

from typing import Literal

from pydantic import BaseModel

from app.api.v1.dto.common import UtcDatetime


class InvestigationRunOut(BaseModel):
    id: str
    case_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    current_node: str | None
    error: str | None
    created_at: UtcDatetime
    started_at: UtcDatetime | None
    finished_at: UtcDatetime | None


class InvestigationEventOut(BaseModel):
    """One progress event; also the JSON payload of each SSE `data:` line."""

    seq: int
    node: str
    status: Literal["started", "succeeded", "failed", "skipped", "info"]
    message: str
    # Set on a node's (or the run's) final event: how long it took, in milliseconds.
    duration_ms: int | None = None
    created_at: UtcDatetime
