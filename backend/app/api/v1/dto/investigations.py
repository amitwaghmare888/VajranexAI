"""Response bodies for investigation runs and their events."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class InvestigationRunOut(BaseModel):
    id: str
    case_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    current_node: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class InvestigationEventOut(BaseModel):
    """One progress event; also the JSON payload of each SSE `data:` line."""

    seq: int
    node: str
    status: Literal["started", "succeeded", "failed", "skipped", "info"]
    message: str
    created_at: datetime
