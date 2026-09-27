"""Corroboration: turn signals and graph facts into claims (provenance-claims skill).

Rules:
- Independence is by signal `family` (`core.schemas.SignalFamily`). Within a family only the
  strongest signal counts. The pattern rules and the decision layer's rules backend are both
  "lexical", so keyword evidence alone is at most INFERRED.
- Confidence is noisy-OR over families, 1 - prod(1 - c_family), capped at 0.97.
- CONFIRMED needs two or more families and confidence >= 0.8; one family is INFERRED; a claim
  from a context template, or with confidence below 0.5, is CONTEXT. The decision layer is one
  family, so it can never confirm a claim on its own.
- Severity is the highest supporting severity, one level higher when CONFIRMED.
- Every claim carries its supporting artifacts (a claim without support is a bug).
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.core.schemas import ClaimStatus, Severity, Signal, SignalFamily, StageId
from app.corroboration.templates import (
    IDENTIFIER_REUSE_ID,
    IDENTIFIER_REUSE_STATEMENT,
    ORGANIZATION_CLAIM_ID,
    ORGANIZATION_CLAIM_STATEMENT,
    SIGNAL_TEMPLATES,
    SignalTemplate,
)

CONFIDENCE_CAP = 0.97
CONFIRMED_MIN_FAMILIES = 2
CONFIRMED_MIN_CONFIDENCE = 0.8
CONTEXT_BELOW = 0.5
# Identifier reuse: 0.6 for one other case, +0.1 per extra case, at most 0.9.
REUSE_BASE, REUSE_STEP, REUSE_MAX = 0.6, 0.1, 0.9
ORGANIZATION_CONFIDENCE = 0.5
KG_FAMILY: SignalFamily = "kg_cross_case"

SEVERITY_ORDER: tuple[Severity, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


@dataclass(frozen=True, slots=True)
class Support:
    artifact_id: str
    family: SignalFamily
    weight: float


@dataclass(frozen=True, slots=True)
class ClaimDraft:
    template_id: str
    statement: str
    status: ClaimStatus
    severity: Severity
    confidence: float
    stage: StageId | None
    mitre_ids: tuple[str, ...]
    supports: tuple[Support, ...]

    def __post_init__(self) -> None:
        if not self.supports:
            raise ValueError(f"claim {self.template_id!r} has no supporting artifact")


@dataclass(frozen=True, slots=True)
class ReuseFact:
    """An identifier of this case seen in other cases, with the artifact recording it."""

    type: str
    label: str
    other_cases: int
    artifact_id: str


@dataclass(frozen=True, slots=True)
class OrganizationFact:
    label: str
    artifact_id: str
    family: SignalFamily


def combine(family_confidences: Iterable[float]) -> float:
    """Noisy-OR over independent families, capped, rounded to two decimals."""
    remaining = 1.0
    for confidence in family_confidences:
        remaining *= 1.0 - confidence
    return round(min(CONFIDENCE_CAP, 1.0 - remaining), 2)


def status_for(n_families: int, confidence: float, *, context: bool = False) -> ClaimStatus:
    if context or confidence < CONTEXT_BELOW:
        return "CONTEXT"
    if n_families >= CONFIRMED_MIN_FAMILIES and confidence >= CONFIRMED_MIN_CONFIDENCE:
        return "CONFIRMED"
    return "INFERRED"


def severity_for(severities: Iterable[Severity], status: ClaimStatus) -> Severity:
    level = max(SEVERITY_ORDER.index(s) for s in severities)
    if status == "CONFIRMED":
        level = min(level + 1, len(SEVERITY_ORDER) - 1)
    return SEVERITY_ORDER[level]


def claims_from_signals(
    signals: Sequence[Signal], templates: Sequence[SignalTemplate] = SIGNAL_TEMPLATES
) -> list[ClaimDraft]:
    claims = []
    for template in templates:
        matching = [s for s in signals if s.name.startswith(template.signal_prefixes)]
        if not matching:
            continue
        best: dict[str, float] = {}
        for signal in matching:
            best[signal.family] = max(best.get(signal.family, 0.0), signal.confidence)
        confidence = combine(best.values())
        status = status_for(len(best), confidence, context=template.kind == "context")
        supports: dict[str, Support] = {}
        for signal in matching:
            supports.setdefault(
                signal.artifact_id, Support(signal.artifact_id, signal.family, signal.confidence)
            )
        claims.append(
            ClaimDraft(
                template_id=template.id,
                statement=template.statement,
                status=status,
                severity=severity_for((s.severity for s in matching), status),
                confidence=confidence,
                stage=template.stage,
                mitre_ids=template.mitre_ids,
                supports=tuple(supports.values()),
            )
        )
    return claims


def claims_from_reuse(facts: Sequence[ReuseFact]) -> list[ClaimDraft]:
    """One INFERRED claim per reused identifier (the graph is one family)."""
    claims = []
    for fact in facts:
        confidence = round(min(REUSE_MAX, REUSE_BASE + REUSE_STEP * (fact.other_cases - 1)), 2)
        claims.append(
            ClaimDraft(
                template_id=IDENTIFIER_REUSE_ID,
                statement=IDENTIFIER_REUSE_STATEMENT.format(
                    type=fact.type, label=fact.label, n=fact.other_cases
                ),
                status=status_for(1, confidence),
                severity="MEDIUM",
                confidence=confidence,
                stage=None,
                mitre_ids=(),
                supports=(Support(fact.artifact_id, KG_FAMILY, confidence),),
            )
        )
    return claims


def claims_from_organizations(facts: Sequence[OrganizationFact]) -> list[ClaimDraft]:
    """CONTEXT claims: the organisation a message names explains, it does not accuse."""
    by_label: dict[str, list[OrganizationFact]] = {}
    for fact in facts:
        by_label.setdefault(fact.label.casefold(), []).append(fact)
    return [
        ClaimDraft(
            template_id=ORGANIZATION_CLAIM_ID,
            statement=ORGANIZATION_CLAIM_STATEMENT.format(label=group[0].label),
            status="CONTEXT",
            severity="LOW",
            confidence=ORGANIZATION_CONFIDENCE,
            stage=None,
            mitre_ids=(),
            supports=tuple(
                {
                    f.artifact_id: Support(f.artifact_id, f.family, ORGANIZATION_CONFIDENCE)
                    for f in group
                }.values()
            ),
        )
        for group in by_label.values()
    ]
