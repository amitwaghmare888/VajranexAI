"""Deterministic CaseReport construction (explainable-report skill).

Risk comes from claim severities, never from an LLM. Recommended actions come from
`report/actions.yaml`. The narrative starts as a template; `report/narrative.py` may replace it
with an LLM text that passed the fact check.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from app.core.schemas import (
    CaseReport,
    ReportClaim,
    ReportIdentifier,
    ReportPrediction,
    ReportStage,
    Severity,
    StageAssessment,
    StagePrediction,
)
from app.corroboration.engine import SEVERITY_ORDER
from app.stages.taxonomy import stage_name

ACTIONS_FILE = Path(__file__).with_name("actions.yaml")
RATIONALE_CLAIMS = 3
# Identifiers a freeze request can name (bank accounts and UPI IDs); an amount alone cannot.
PAYMENT_IDENTIFIER_TYPES = frozenset({"Account"})
ALWAYS_LIMITED = (
    "Next-stage predictions come from a hand-set transition prior and are assessments, "
    "not certainties.",
    "Pattern weights and decision thresholds are not yet calibrated on labelled data.",
)


@dataclass(frozen=True, slots=True)
class ReportInputs:
    case_id: str
    run_id: str
    claims: Sequence[ReportClaim]
    stage: StageAssessment
    predictions: Sequence[StagePrediction]
    identifiers: Sequence[ReportIdentifier]
    entity_counts: dict[str, int]
    limitations: Sequence[str]
    evidence_count: int
    claim_templates: frozenset[str]


@cache
def load_actions(path: Path = ACTIONS_FILE) -> dict[str, Any]:
    actions: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return actions


def risk_level(claims: Sequence[ReportClaim]) -> Severity:
    """Highest severity among CONFIRMED and INFERRED claims; LOW when there are none."""
    levels = [SEVERITY_ORDER.index(c.severity) for c in claims if c.status != "CONTEXT"]
    return SEVERITY_ORDER[max(levels, default=0)]


def needs_no_action(risk: Severity, identifiers: Sequence[ReportIdentifier]) -> bool:
    """LOW risk with no account or UPI ID: nothing to freeze or report."""
    return risk == "LOW" and not any(i.type in PAYMENT_IDENTIFIER_TYPES for i in identifiers)


def recommended_actions(
    current: str | None,
    predictions: Sequence[StagePrediction],
    templates: frozenset[str],
    *,
    no_action: bool = False,
) -> list[str]:
    """Stage, claim and default actions from `actions.yaml`; only the `low_risk` advice when
    `no_action` (see `needs_no_action`)."""
    table = load_actions()
    if no_action:
        return list(table["low_risk"])
    stages = [s for s in (current, predictions[0].stage if predictions else None) if s]
    ordered = [a for s in stages for a in table["stages"].get(s, [])]
    ordered += [a for t in sorted(templates) for a in table["claims"].get(t, [])]
    ordered += table["default"]
    return list(dict.fromkeys(ordered))


def build_report(inputs: ReportInputs, generated_at: datetime) -> CaseReport:
    ranked = sorted(
        (c for c in inputs.claims if c.status != "CONTEXT"),
        key=lambda c: (-SEVERITY_ORDER.index(c.severity), -c.confidence),
    )
    current = inputs.stage.current
    risk = risk_level(inputs.claims)
    limitations = list(dict.fromkeys([*inputs.limitations, *ALWAYS_LIMITED]))
    if inputs.evidence_count == 1:
        limitations.append("The assessment rests on a single evidence item.")
    report = CaseReport(
        case_id=inputs.case_id,
        run_id=inputs.run_id,
        generated_at=generated_at,
        risk_level=risk,
        risk_rationale=[
            f"{c.status.capitalize()}: {c.statement} (confidence {c.confidence:.2f})"
            for c in ranked[:RATIONALE_CLAIMS]
        ],
        current_stage=ReportStage(
            id=current,
            name=stage_name(current),
            confidence=inputs.stage.confidence,
            artifact_ids=inputs.stage.evidence_per_stage.get(current, []),
            reasons=inputs.stage.reasons.get(current, []),
        )
        if current
        else None,
        reached_stages=list(inputs.stage.reached),
        stages=[
            ReportStage(
                id=stage_id,  # type: ignore[arg-type]  # score keys are StageIds
                name=stage_name(stage_id),
                confidence=score,
                artifact_ids=inputs.stage.evidence_per_stage.get(stage_id, []),
                reached=stage_id in inputs.stage.reached,
                reasons=inputs.stage.reasons.get(stage_id, []),
            )
            for stage_id, score in inputs.stage.scores.items()
        ],
        predicted_next=[
            ReportPrediction(
                id=p.stage, name=stage_name(p.stage), probability=p.probability, because=p.because
            )
            for p in inputs.predictions
        ],
        claims=list(inputs.claims),
        identifiers=list(inputs.identifiers),
        entities_summary=dict(sorted(inputs.entity_counts.items())),
        recommended_actions=recommended_actions(
            current,
            inputs.predictions,
            inputs.claim_templates,
            no_action=needs_no_action(risk, inputs.identifiers),
        ),
        limitations=limitations,
        narrative="",
        narrative_source="template",
    )
    return report.model_copy(update={"narrative": template_narrative(report)})


def template_narrative(report: CaseReport) -> str:
    """Plain summary from the structured fields only (used offline or when the LLM fails)."""
    parts = [f"Overall risk is {report.risk_level.lower()}."]
    top = [c for c in report.claims if c.status != "CONTEXT"][:2]
    if top:
        parts.append(
            " ".join(f"{c.statement} ({c.status.lower()}, {c.confidence:.2f})." for c in top)
        )
    if report.current_stage:
        parts.append(
            f"The case is assessed to be at {report.current_stage.name} "
            f"(confidence {report.current_stage.confidence:.2f})."
        )
    if report.predicted_next:
        likely = ", ".join(f"{p.name} ({p.probability:.2f})" for p in report.predicted_next)
        parts.append(f"Likely next stages: {likely}. This is an assessment, not a certainty.")
    if needs_no_action(report.risk_level, report.identifiers):
        parts.extend(report.recommended_actions)
    elif report.recommended_actions:
        parts.append(f"First step: {report.recommended_actions[0]}")
    return " ".join(parts)


def entity_counts(types: Sequence[str]) -> dict[str, int]:
    return dict(Counter(types))
