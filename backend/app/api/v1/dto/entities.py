"""Response body of `/api/v1/entities/{key}` (the entity profile)."""

from pydantic import BaseModel, ConfigDict

from app.api.v1.dto.claims import ExcerptOut
from app.api.v1.dto.common import UtcDatetime
from app.api.v1.dto.graph import GraphNodeOut


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EntityCaseOut(_Out):
    id: str
    reference: str
    title: str
    risk_level: str | None
    current_stage: str | None
    # When evidence mentioning the entity was added to this case.
    first_seen: UtcDatetime
    last_seen: UtcDatetime


class VerdictRecordOut(_Out):
    source: str
    verdict: str
    score: float
    checked_at: UtcDatetime
    case_id: str


class EntityClaimOut(_Out):
    id: str
    case_id: str
    statement: str
    status: str
    severity: str
    confidence: float


class EntityExcerptOut(ExcerptOut):
    model_config = ConfigDict(from_attributes=True)


class EntityEvidenceOut(_Out):
    artifact_id: str
    case_id: str
    evidence_id: str
    evidence_name: str
    evidence_kind: str
    evidence_sha256: str
    seen_at: UtcDatetime
    excerpt: EntityExcerptOut | None


class EntityProfileOut(_Out):
    node: GraphNodeOut
    first_seen: UtcDatetime | None
    last_seen: UtcDatetime | None
    # What the entity is in the evidence ("Payment identifier", "Hosting domain", ...).
    roles: list[str]
    # Cases whose evidence mentions it, most recently seen first.
    cases: list[EntityCaseOut]
    # Every answered threat-intelligence verdict about it, newest first.
    verdicts: list[VerdictRecordOut]
    # Claims of those cases' latest runs that rest on it or name it.
    claims: list[EntityClaimOut]
    # Evidence excerpts mentioning it (newest 20), with the evidence SHA-256.
    evidence: list[EntityEvidenceOut]
