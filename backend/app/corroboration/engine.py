"""Corroboration: turn signals and graph facts into claims (provenance-claims skill).

Rules:
- Independence is by signal `family` (`core.schemas.SignalFamily`). Within a family only the
  strongest signal counts. The pattern rules and the decision layer's rules backend are both
  "lexical", so keyword evidence alone is at most INFERRED.
- Confidence is noisy-OR over families, 1 - prod(1 - c_family), capped at 0.97.
- CONFIRMED needs two or more families and confidence >= 0.8; one family is INFERRED; a claim
  from a context template, or with confidence below 0.5, is CONTEXT. The decision layer is one
  family, so it can never confirm a claim on its own.
- A template's `strong_prefixes` signals count only at the decision layer's signal strength.
- Severity is the highest supporting severity, one level higher when CONFIRMED.
- Every claim carries its supporting artifacts (a claim without support is a bug).
- Link claims are per link: signals about different links never corroborate each other.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.core.normalize import defang, organization_key, organization_name
from app.core.schemas import ClaimStatus, Severity, Signal, SignalFamily, StageId
from app.core.text import plural
from app.corroboration.templates import (
    IDENTIFIER_REUSE_ID,
    IDENTIFIER_REUSE_STATEMENT,
    LOOKALIKE_CLAIM_ID,
    LOOKALIKE_CLAIM_STATEMENT,
    LOOKALIKE_MITRE_IDS,
    LOOKALIKE_STAGE,
    ORGANIZATION_CLAIM_ID,
    ORGANIZATION_CLAIM_STATEMENT,
    SIGNAL_STRENGTH,
    SIGNAL_TEMPLATES,
    WATCHLIST_CLAIM_ID,
    WATCHLIST_CLAIM_STATEMENT,
    SignalTemplate,
)

CONFIDENCE_CAP = 0.97
CONFIRMED_MIN_FAMILIES = 2
CONFIRMED_MIN_CONFIDENCE = 0.8
CONTEXT_BELOW = 0.5
# Identifier reuse: 0.6 for one other case, +0.1 per extra case, at most 0.9.
REUSE_BASE, REUSE_STEP, REUSE_MAX = 0.6, 0.1, 0.9
ORGANIZATION_CONFIDENCE = 0.5
# The evidence naming a brand counts like a named organisation (it explains, it is not proof).
BRAND_MENTION_CONFIDENCE = ORGANIZATION_CONFIDENCE
KG_FAMILY: SignalFamily = "kg_cross_case"
# A watchlist entry is an investigator's earlier judgement: one family, so a match alone is
# INFERRED at most and needs independent evidence to be CONFIRMED.
WATCHLIST_FAMILY: SignalFamily = "watchlist"
WATCHLIST_CONFIDENCE: dict[str, float] = {"malicious": 0.85, "suspicious": 0.6}
WATCHLIST_SEVERITY: dict[str, Severity] = {"malicious": "HIGH", "suspicious": "MEDIUM"}
URL_HEURISTIC_FAMILY: SignalFamily = "url_heuristic"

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


@dataclass(frozen=True, slots=True)
class LookalikeFact:
    """A `brand_lookalike` heuristic: `domain` imitates `brand` (display name `brand_name`)."""

    domain: str
    brand: str
    brand_name: str
    artifact_id: str
    confidence: float
    severity: Severity


@dataclass(frozen=True, slots=True)
class BrandMention:
    """Evidence text (or an extracted organisation) naming `brand`."""

    brand: str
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
    """One claim per template with matching signals (per subject for `per_subject` templates);
    a template with anchors needs at least one anchoring signal."""
    claims = []
    for template in templates:
        matching = [s for s in signals if _matches(template, s)]
        groups: dict[str | None, list[Signal]] = {}
        for signal in matching:
            if template.per_subject and not signal.subject:
                continue
            groups.setdefault(signal.subject if template.per_subject else None, []).append(signal)
        for subject, group in groups.items():
            anchors = template.anchor_prefixes
            if anchors and not any(s.name.startswith(anchors) for s in group):
                continue
            statement = template.statement.format(subject=defang(subject or ""))
            claims.append(_signal_claim(template, statement, group))
    return claims


def _matches(template: SignalTemplate, signal: Signal) -> bool:
    if signal.name.startswith(template.signal_prefixes):
        return True
    return signal.name.startswith(template.strong_prefixes) and signal.confidence >= SIGNAL_STRENGTH


def _signal_claim(template: SignalTemplate, statement: str, signals: list[Signal]) -> ClaimDraft:
    best: dict[str, float] = {}
    for signal in signals:
        best[signal.family] = max(best.get(signal.family, 0.0), signal.confidence)
    confidence = combine(best.values())
    status = status_for(len(best), confidence, context=template.kind == "context")
    supports: dict[str, Support] = {}
    for signal in signals:
        supports.setdefault(
            signal.artifact_id, Support(signal.artifact_id, signal.family, signal.confidence)
        )
    return ClaimDraft(
        template_id=template.id,
        statement=statement,
        status=status,
        severity=severity_for((s.severity for s in signals), status),
        confidence=confidence,
        stage=template.stage,
        mitre_ids=template.mitre_ids,
        supports=tuple(supports.values()),
    )


def claims_from_lookalikes(
    lookalikes: Sequence[LookalikeFact], mentions: Sequence[BrandMention]
) -> list[ClaimDraft]:
    """One claim per look-alike domain whose brand the evidence also names. The domain
    heuristic and each naming family are independent; without a mention there is no claim."""
    by_domain: dict[tuple[str, str], list[LookalikeFact]] = {}
    for fact in lookalikes:
        by_domain.setdefault((fact.domain, fact.brand), []).append(fact)
    claims = []
    for (domain, brand), facts in by_domain.items():
        named = [m for m in mentions if m.brand == brand]
        if not named:
            continue
        best = {URL_HEURISTIC_FAMILY: max(f.confidence for f in facts)}
        best |= {m.family: BRAND_MENTION_CONFIDENCE for m in named}
        confidence = combine(best.values())
        status = status_for(len(best), confidence)
        supports = {
            f.artifact_id: Support(f.artifact_id, URL_HEURISTIC_FAMILY, f.confidence) for f in facts
        }
        for m in named:
            supports.setdefault(
                m.artifact_id, Support(m.artifact_id, m.family, BRAND_MENTION_CONFIDENCE)
            )
        claims.append(
            ClaimDraft(
                template_id=LOOKALIKE_CLAIM_ID,
                statement=LOOKALIKE_CLAIM_STATEMENT.format(
                    domain=defang(domain), brand=facts[0].brand_name
                ),
                status=status,
                severity=severity_for([f.severity for f in facts], status),
                confidence=confidence,
                stage=LOOKALIKE_STAGE,
                mitre_ids=LOOKALIKE_MITRE_IDS,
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
                    type=fact.type,
                    # Links written as everywhere else in claims: defanged.
                    label=defang(fact.label) if fact.type in ("URL", "Domain") else fact.label,
                    cases=plural(fact.other_cases, "other case"),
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


@dataclass(frozen=True, slots=True)
class WatchlistFact:
    """A watchlisted identifier found in this case (`status`: malicious or suspicious)."""

    type: str
    label: str
    status: str
    artifact_id: str


def claims_from_watchlist(facts: Sequence[WatchlistFact]) -> list[ClaimDraft]:
    """One claim per watchlisted identifier found again (the watchlist is one family)."""
    return [
        ClaimDraft(
            template_id=WATCHLIST_CLAIM_ID,
            statement=WATCHLIST_CLAIM_STATEMENT.format(
                type=fact.type, label=fact.label, status=fact.status
            ),
            status=status_for(1, WATCHLIST_CONFIDENCE[fact.status]),
            severity=WATCHLIST_SEVERITY[fact.status],
            confidence=WATCHLIST_CONFIDENCE[fact.status],
            stage=None,
            mitre_ids=(),
            supports=(
                Support(fact.artifact_id, WATCHLIST_FAMILY, WATCHLIST_CONFIDENCE[fact.status]),
            ),
        )
        for fact in facts
    ]


def _display_name(group: Sequence[OrganizationFact]) -> str:
    """The first cleaned name that is written with capitals, else the first one."""
    names = [organization_name(f.label) for f in group]
    return next((n for n in names if n != n.lower()), names[0])


def claims_from_organizations(facts: Sequence[OrganizationFact]) -> list[ClaimDraft]:
    """CONTEXT claims: the organisation a message names explains, it does not accuse."""
    by_label: dict[str, list[OrganizationFact]] = {}
    for fact in facts:
        by_label.setdefault(organization_key(fact.label), []).append(fact)
    return [
        ClaimDraft(
            template_id=ORGANIZATION_CLAIM_ID,
            statement=ORGANIZATION_CLAIM_STATEMENT.format(label=_display_name(group)),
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
