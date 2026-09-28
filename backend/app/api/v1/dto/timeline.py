"""Response body of `/api/v1/cases/{id}/timeline`."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.api.v1.dto.common import UtcDatetime
from app.core.schemas import StageId


class TimelineHintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stage: StageId
    reason: str


class TimelineItemOut(BaseModel):
    """One evidence item placed in time. `excerpt` is evidence text: render it as text."""

    model_config = ConfigDict(from_attributes=True)

    evidence_id: str
    kind: str
    source_name: str
    occurred_at: UtcDatetime
    time_source: Literal["message", "document", "event", "added"]
    sender: str | None
    excerpt: str | None
    media: str | None
    parent_evidence_id: str | None
    stage_hints: list[TimelineHintOut]
    simulated: bool
