"""Ablation modes A to D from one captured run (docs/EVALUATION.md, section 5).

A to C are "isolated" decisions: no corroboration, no knowledge graph. Risk is the highest
severity of a used signal with confidence of at least `ISOLATED_MIN_CONFIDENCE` (the same bar
below which the corroboration engine calls a claim CONTEXT), stages come from the used hints
alone, and the next stage from the prior row with no graph boosts. D is the system's own report.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.schemas import Severity, Signal, StageHint, StageId
from app.corroboration.engine import CONTEXT_BELOW, SEVERITY_ORDER
from app.stages.classifier import StageConfig, classify, predict_next
from eval.harness import Captured

Mode = Literal["A", "B", "C", "D"]
MODES: tuple[Mode, ...] = ("A", "B", "C", "D")
MODE_NAMES: dict[str, str] = {
    "A": "A. Pattern rules only",
    "B": "B. A + decision layer (rules backend)",
    "C": "C. B + threat intelligence (fixtures)",
    "D": "D. Full system",
    "D_isolated": "D without cross-case (own workspace)",
}
ISOLATED_MIN_CONFIDENCE = CONTEXT_BELOW
Family = Literal["pattern", "decision", "url"]
_USES: dict[Mode, frozenset[Family]] = {
    "A": frozenset({"pattern"}),
    "B": frozenset({"pattern", "decision"}),
    "C": frozenset({"pattern", "decision", "url"}),
}
URL_AGENT = "url_agent"


@dataclass(frozen=True, slots=True)
class Outcome:
    """One mode's answer for one item."""

    risk: Severity
    reached: list[StageId]
    current: StageId | None
    predicted: list[StageId]

    @property
    def scam(self) -> bool:
        """Detection rule: risk MEDIUM or above."""
        return SEVERITY_ORDER.index(self.risk) >= SEVERITY_ORDER.index("MEDIUM")


def outcome(captured: Captured, mode: Mode, config: StageConfig | None = None) -> Outcome:
    """The answer of `mode` for one captured run."""
    if mode == "D":
        return full(captured)
    signals, hints = used(captured, _USES[mode])
    return isolated(signals, hints, config)


def full(captured: Captured) -> Outcome:
    report = captured.report
    current = report.get("current_stage")
    return Outcome(
        risk=report["risk_level"],
        reached=list(report["reached_stages"]),
        current=current["id"] if current else None,
        predicted=[p["id"] for p in report["predicted_next"]],
    )


def isolated(
    signals: Sequence[Signal], hints: Sequence[StageHint], config: StageConfig | None = None
) -> Outcome:
    levels = [
        SEVERITY_ORDER.index(s.severity) for s in signals if s.confidence >= ISOLATED_MIN_CONFIDENCE
    ]
    assessment = classify(hints, [], config)
    predictions = predict_next(assessment.current, {}, set(), config, reached=assessment.reached)
    return Outcome(
        risk=SEVERITY_ORDER[max(levels, default=0)],
        reached=list(assessment.reached),
        current=assessment.current,
        predicted=[p.stage for p in predictions],
    )


def used(captured: Captured, families: frozenset[Family]) -> tuple[list[Signal], list[StageHint]]:
    """The signals and stage hints of the given families.

    Pattern and decision-layer output both come from the text agent; a hint is a pattern hint
    when every artifact it cites is a pattern match, otherwise it is the decision layer's stage
    choice. Everything the URL agent produced (local link heuristics and threat-intelligence
    verdicts) is the "url" family.
    """
    signals: list[Signal] = []
    hints: list[StageHint] = []
    for finding in captured.findings:
        if finding.agent == URL_AGENT:
            if "url" in families:
                signals += finding.signals
                hints += finding.stage_hints
            continue
        pattern_artifacts = {s.artifact_id for s in finding.signals if _family(s) == "pattern"}
        signals += [s for s in finding.signals if _family(s) in families]
        for hint in finding.stage_hints:
            kind: Family = "pattern" if set(hint.artifact_ids) <= pattern_artifacts else "decision"
            if kind in families:
                hints.append(hint)
    return signals, hints


def _family(signal: Signal) -> Family | None:
    if signal.name.startswith("pattern:"):
        return "pattern"
    if signal.name.startswith("decide:"):
        return "decision"
    return None
