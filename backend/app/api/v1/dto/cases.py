"""Request and response bodies for `/api/v1/cases` and case evidence."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.api.v1.dto.common import UtcDatetime
from app.core.schemas import Severity, StageId
from app.repositories.models import CASE_DESCRIPTION_MAX_LENGTH, CASE_TITLE_MAX_LENGTH
from app.services.case_service import CaseSummary

# Pasted text evidence limit (about 100 KB): a long WhatsApp thread fits, a dump does not.
MAX_TEXT_EVIDENCE_CHARS = 100_000


class CaseCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=CASE_TITLE_MAX_LENGTH)
    description: str | None = Field(default=None, max_length=CASE_DESCRIPTION_MAX_LENGTH)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title is required")
        return value

    @field_validator("description")
    @classmethod
    def _blank_description_is_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class PredictedStageOut(BaseModel):
    stage: StageId
    probability: float


class CaseOut(BaseModel):
    id: str
    reference: str
    title: str
    description: str | None
    status: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    risk_level: Severity | None
    current_stage: StageId | None
    current_stage_confidence: float | None
    predicted_next: list[PredictedStageOut]
    linked_case_count: int
    evidence_count: int

    @classmethod
    def of(cls, summary: CaseSummary) -> "CaseOut":
        case = summary.case
        return cls(
            id=case.id,
            reference=case.reference,
            title=case.title,
            description=case.description,
            status=case.status,
            created_at=case.created_at,
            updated_at=case.updated_at,
            risk_level=case.risk_level,  # type: ignore[arg-type]  # validated on write
            current_stage=case.current_stage,  # type: ignore[arg-type]
            current_stage_confidence=case.current_stage_confidence,
            predicted_next=[PredictedStageOut.model_validate(p) for p in case.predicted_next_json],
            linked_case_count=case.linked_case_count,
            evidence_count=summary.evidence_count,
        )


class CasePageOut(BaseModel):
    items: list[CaseOut]
    next_cursor: str | None


class EvidenceCreateIn(BaseModel):
    kind: Literal["text", "chat"] = "text"
    text: str = Field(min_length=1, max_length=MAX_TEXT_EVIDENCE_CHARS)
    source_name: str = Field(default="Pasted text", min_length=1, max_length=255)


class EvidenceOut(BaseModel):
    id: str
    case_id: str
    kind: str
    source_name: str
    sha256: str
    size_bytes: int
    created_at: UtcDatetime


class GraphNodeData(BaseModel):
    id: str
    label: str
    type: str
    value: str
    case_count: int


class GraphEdgeData(BaseModel):
    id: str
    source: str
    target: str
    label: str
    artifact_id: str | None


class GraphNodeOut(BaseModel):
    data: GraphNodeData


class GraphEdgeOut(BaseModel):
    data: GraphEdgeData


class CaseGraphOut(BaseModel):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]
