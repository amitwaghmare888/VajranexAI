"""Shared contracts passed between modules (see the vajranex-architecture skill).

Every specialist agent returns an `AgentFinding`; modules never exchange free-form dicts.
New shared types belong in this file only.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# `message` is one message split from a chat export (derived, linked to its parent file);
# `image` is a screenshot or photo.
EvidenceKind = Literal[
    "text", "chat", "message", "pdf", "image", "url", "audio", "telecom_event", "transaction"
]
EntityType = Literal[
    "Person",
    "Phone",
    "Email",
    "URL",
    "Domain",
    "IP",
    "Account",
    "Organization",
    "Message",
    "Document",
    "Transaction",
    "Device",
]
StageId = Literal[
    "S1_INITIAL_CONTACT",
    "S2_SOCIAL_ENGINEERING",
    "S3_PHISHING_DELIVERY",
    "S4_CREDENTIAL_HARVEST",
    "S5_IMPERSONATION",
    "S6_ACCOUNT_TAKEOVER",
    "S7_FINANCIAL_EXPLOITATION",
    "S8_MONEY_MOVEMENT",
]
Severity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
# Independent evidence sources for corroboration (provenance-claims skill). Two signals of one
# family never corroborate each other. Keyword methods share "lexical": the pattern rules and
# the decision layer's rules backend are one family. Each external threat-intelligence source
# is its own family.
SignalFamily = Literal[
    "lexical",
    "llm",
    "laya",
    "url_heuristic",
    "virustotal",
    "safe_browsing",
    "urlhaus",
    "ipqs_url",
    "abuseipdb",
    "ipqs_phone",
    "document",
    "ocr",
    "audio_spectral",
    "telecom",
    "kg_cross_case",
    "watchlist",
]
ClaimStatus = Literal["CONFIRMED", "INFERRED", "CONTEXT"]


class _Contract(BaseModel):
    """Base for contracts: unknown keys are rejected so agents cannot add ad-hoc fields."""

    model_config = ConfigDict(extra="forbid")


class EvidenceItem(_Contract):
    """One piece of evidence in a case. `sha256` is of the raw uploaded bytes."""

    id: str
    case_id: str
    kind: EvidenceKind
    sha256: str
    source_name: str
    storage_path: str | None = None
    text: str | None = None
    parent_id: str | None = None
    # How derived evidence was made ("whatsapp", "ocr"), from the evidence metadata.
    origin: str | None = None


class Entity(_Contract):
    """An identifier or actor. `value` is normalized (e.g. E.164 phone), `raw` is as seen."""

    type: EntityType
    value: str
    raw: str
    # Artifact that recorded this mention (graph edges cite it, skill knowledge-graph rule 3).
    artifact_id: str | None = None


class Relation(_Contract):
    """A directed relation between two entities, e.g. Phone -[MENTIONED_IN]-> Message."""

    src: Entity
    rel: str
    dst: Entity
    artifact_id: str | None = None


class Signal(_Contract):
    """A single observation from one tool. `family` groups tools for corroboration independence."""

    name: str
    family: SignalFamily
    severity: Severity
    confidence: float = Field(ge=0.0, le=1.0)
    detail: str
    artifact_id: str
    # The indicator the signal is about (a canonical URL), for claims made per link.
    subject: str | None = None


class StageHint(_Contract):
    """Evidence that the case has reached a fraud stage, citing provenance artifacts."""

    stage: StageId
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    artifact_ids: list[str]


class AgentFinding(_Contract):
    """The only output type of a specialist agent."""

    agent: str
    evidence_id: str
    tool_run_ids: list[str]
    entities: list[Entity]
    relations: list[Relation]
    signals: list[Signal]
    stage_hints: list[StageHint]
    summary: str


class StageAssessment(_Contract):
    """Current-stage classification (fraud-stage-prediction skill). `current` is the latest
    stage in lifecycle order whose score reaches the threshold; None when no stage does."""

    current: StageId | None
    confidence: float = Field(ge=0.0, le=1.0)
    reached: list[StageId]
    scores: dict[str, float]
    evidence_per_stage: dict[str, list[str]]
    # Human-readable contributions per stage (hint reasons and claim statements).
    reasons: dict[str, list[str]] = Field(default_factory=dict)


class StagePrediction(_Contract):
    """One candidate next stage. Always an assessment, never a certainty."""

    stage: StageId
    probability: float = Field(ge=0.0, le=1.0)
    because: list[str]


class ReportSupport(_Contract):
    artifact_id: str
    tool: str
    family: str
    excerpt: str | None


class ReportClaim(_Contract):
    id: str
    statement: str
    status: ClaimStatus
    severity: Severity
    confidence: float
    stage: StageId | None
    mitre_ids: list[str]
    support: list[ReportSupport]


class ReportStage(_Contract):
    id: StageId
    name: str
    confidence: float
    artifact_ids: list[str]
    reached: bool = True
    # What contributed to this stage (hint reasons, claim statements), for the UI tooltip.
    reasons: list[str] = Field(default_factory=list)


class ReportPrediction(_Contract):
    id: StageId
    name: str
    probability: float
    because: list[str]


class ReportIdentifier(_Contract):
    type: EntityType
    value: str
    label: str
    other_case_ids: list[str] = Field(default_factory=list)
    # Links only: threat-intelligence source -> "malicious" or "suspicious" (sources that
    # flagged it; clean and unknown answers are left out).
    threat_intel: dict[str, str] = Field(default_factory=dict)


class CaseReport(_Contract):
    """The explainable case report (explainable-report skill). Every field except `narrative`
    is built deterministically; the narrative is written only from these fields."""

    case_id: str
    run_id: str
    generated_at: datetime
    risk_level: Severity
    risk_rationale: list[str]
    current_stage: ReportStage | None
    reached_stages: list[StageId] = Field(default_factory=list)
    # Every stage with any evidence, in lifecycle order (reached or not), with its reasons.
    stages: list[ReportStage] = Field(default_factory=list)
    predicted_next: list[ReportPrediction]
    claims: list[ReportClaim]
    identifiers: list[ReportIdentifier]
    entities_summary: dict[str, int]
    recommended_actions: list[str]
    limitations: list[str]
    narrative: str
    narrative_source: Literal["llm", "template"]
    narrative_model: str | None = None
    # True while the LLM narrative is being written after the run (the template shows meanwhile).
    narrative_pending: bool = False
