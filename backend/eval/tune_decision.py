"""EVAL-1 candidates on the DEV split only (docs/EVALUATION.md, section 7.4).

The coordinated-indicators claim read only `decide:is_fraud_related`, so the decision layer's
other strong answers never reached a claim. This runs the dev messages and the benign trial pack
once, then rebuilds that claim under each candidate rule from the captured signals (the other
claims stay as captured) and recomputes risk, without re-running the pipeline. The adopted rule
(the template in `app/corroboration/templates.py`) must reproduce the captured risk exactly.
Never reads the test split.

    uv run python -m eval.tune_decision    (writes eval/results/dev/decision_tuning.json)
"""

import asyncio
import dataclasses
import logging
import re
import shutil
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import structlog

from app.core.schemas import Severity, Signal
from app.corroboration.engine import SEVERITY_ORDER, ClaimDraft, claims_from_signals
from app.corroboration.templates import SIGNAL_STRENGTH, SIGNAL_TEMPLATES
from app.report.builder import risk_level
from eval import metrics
from eval.collect import run_messages
from eval.dataset import Message, messages_in
from eval.evaluate import claim_correct
from eval.harness import Captured, Harness
from eval.outputs import write_json
from eval.ti import load_listing, write_fixtures

OUT = Path(__file__).with_name("results") / "dev" / "decision_tuning.json"
BENIGN_PACK = Path(__file__).parents[1] / "tests" / "golden" / "benign_trial_pack"
ADOPTED = next(t for t in SIGNAL_TEMPLATES if t.id == "coordinated_scam_indicators")
# The template before EVAL-1, and the same template reading every recorded decision answer.
BEFORE = dataclasses.replace(ADOPTED, strong_prefixes=())
EVERY_ANSWER = dataclasses.replace(BEFORE, signal_prefixes=(*BEFORE.signal_prefixes, "decide:"))
FRAUD_RELATED = "decide:is_fraud_related"
SENDER_SHOWS = ("impersonates_authority", "urgency")  # genuine banks and couriers show both
NO_TEMPLATE = ("threatens_consequence", "moves_off_platform", "unrealistic_offer")
# Safety advice and "not you?" lines that genuine alerts carry (candidate 3).
SAFETY_ADVICE = re.compile(
    r"\bnever (?:asks?|share)|\bdo(?: not|n'?t) share|\bif (?:this|it) (?:was|is) not (?:you|done)"
    r"|\bif not (?:done|made|initiated) by you|\bagar (?:aapne|apne) nahi"
    r"|(?:यदि|अगर)[^।]*नहीं किया",
    re.IGNORECASE,
)

# Does one recorded decision answer (other than is_fraud_related, which the template already
# reads) count towards the coordinated-indicators claim of the message `text`?
Admit = Callable[[str, Signal], bool]
Rule = tuple[Admit, bool]  # (admit, cap a claim with only decision-layer support at MEDIUM)


def strong(min_confidence: float = SIGNAL_STRENGTH, only: Sequence[str] = ()) -> Admit:
    def admit(text: str, signal: Signal) -> bool:
        question = signal.name.removeprefix("decide:")
        return signal.confidence >= min_confidence and (not only or question in only)

    return admit


def _never(text: str, signal: Signal) -> bool:
    return False


def _always(text: str, signal: Signal) -> bool:
    return True


def _strong_without_safety_advice(text: str, signal: Signal) -> bool:
    return strong()(text, signal) and not SAFETY_ADVICE.search(text)


CANDIDATES: dict[str, Rule] = {
    "0. before (is_fraud_related only)": (_never, False),
    "direct fix (every decision answer)": (_always, False),
    "1. answers at signal strength (>= 0.75)": (strong(), False),
    "2. as 1, decision-only claim capped at MEDIUM": (strong(), True),
    "3. as 1, not in a text with safety advice": (_strong_without_safety_advice, False),
    "4. as 1, indicators with no template of their own": (
        strong(only=(*NO_TEMPLATE, *SENDER_SHOWS)),
        False,
    ),
    "5. as 4, without impersonation and urgency (adopted)": (strong(only=NO_TEMPLATE), False),
    "5 at 0.80": (strong(0.8, only=NO_TEMPLATE), False),
}


def rebuild(captured: Captured, text: str, rule: Rule | None) -> list[ClaimDraft]:
    """The captured claims with the coordinated-indicators claim rebuilt under `rule` (None:
    the adopted template)."""
    signals = [s for f in captured.findings for s in f.signals]
    if rule is None:
        rebuilt = claims_from_signals(signals, [ADOPTED])
    else:
        admit, cap = rule
        base = [s for s in signals if s.name.startswith(BEFORE.signal_prefixes)]
        extra = [
            s
            for s in signals
            if s.name.startswith("decide:") and s.name != FRAUD_RELATED and admit(text, s)
        ]
        if cap and all(s.name.startswith("decide:") for s in base):
            extra = [s.model_copy(update={"severity": _at_most_medium(s.severity)}) for s in extra]
        rebuilt = claims_from_signals([*base, *extra], [EVERY_ANSWER])
    return [*rebuilt, *(c for c in captured.claims if c.template_id != ADOPTED.id)]


def _at_most_medium(severity: Severity) -> Severity:
    return min(severity, "MEDIUM", key=SEVERITY_ORDER.index)


def score(
    dev: Sequence[tuple[Message, Captured]],
    benign: dict[str, tuple[str, Captured]],
    rule: Rule | None,
) -> dict[str, Any]:
    risks: list[Severity] = []
    on_genuine: list[str] = []
    flags: list[bool] = []
    for item, captured in dev:
        claims = rebuild(captured, item.text, rule)
        risks.append(risk_level(claims))  # type: ignore[arg-type]  # reads severity and status
        accusing = [c for c in claims if c.template_id == ADOPTED.id and c.status != "CONTEXT"]
        if accusing and item.label != "scam":
            on_genuine.append(item.id)
        flags += [claim_correct(c.template_id, item) for c in accusing]
    scam = [SEVERITY_ORDER.index(r) >= SEVERITY_ORDER.index("MEDIUM") for r in risks]
    pack = {}
    for name, (text, captured) in benign.items():
        claims = rebuild(captured, text, rule)
        pack[name] = {
            "risk": risk_level(claims),  # type: ignore[arg-type]
            "coordinated_claim": any(c.template_id == ADOPTED.id for c in claims),
        }
    ids = [item.id for item, _ in dev]
    labels = [item.label for item, _ in dev]
    return {
        "detection": metrics.binary([lab == "scam" for lab in labels], scam),
        "false_positives": [
            i for i, lab, p in zip(ids, labels, scam, strict=True) if p and lab != "scam"
        ],
        "false_negatives": [
            i for i, lab, p in zip(ids, labels, scam, strict=True) if not p and lab == "scam"
        ],
        "risk": dict(zip(ids, risks, strict=True)),
        "coordinated_claims_on_genuine": on_genuine,
        "coordinated_claims_correct": metrics.share_true(flags),
        "benign_pack": pack,
        "benign_pack_passes": all(
            p["risk"] == "LOW" and not p["coordinated_claim"] for p in pack.values()
        ),
    }


async def capture_runs() -> tuple[list[tuple[Message, Captured]], dict[str, tuple[str, Captured]]]:
    """The dev messages (own workspace each) and the benign trial pack, investigated once."""
    work = Path(tempfile.mkdtemp(prefix="vx-tune-decision-"))
    try:
        fixtures = write_fixtures(load_listing(), work / "ti")
        results = await run_messages(messages_in("dev"), work / "dev", fixtures, shared=False)
        harness = Harness(work / "benign", fixtures)
        benign = {}
        try:
            for path in sorted(BENIGN_PACK.glob("*.txt")):
                text = path.read_text(encoding="utf-8")
                workspace = harness.new_workspace(path.stem)
                benign[path.stem] = (text, await harness.investigate(workspace, [text], path.stem))
        finally:
            await harness.aclose()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return [(r.item, r.isolated) for r in results], benign


async def tune() -> dict[str, Any]:
    dev, benign = await capture_runs()
    adopted = score(dev, benign, None)
    if adopted["risk"] != {item.id: c.report["risk_level"] for item, c in dev}:
        raise RuntimeError("re-scoring does not reproduce the pipeline's risk")
    table = {name: score(dev, benign, rule) for name, rule in CANDIDATES.items()}
    before = table["0. before (is_fraud_related only)"]["risk"]
    for row in [*table.values(), adopted]:
        row["risk_changed"] = {
            k: f"{before[k]} -> {v}" for k, v in row["risk"].items() if v != before[k]
        }
    for row in [*table.values(), adopted]:
        del row["risk"]
    return {"split": "dev", "messages": len(dev), "candidates": table, "pipeline": adopted}


def main() -> None:
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    result = asyncio.run(tune())
    write_json(OUT, result)
    for name, row in [*result["candidates"].items(), ("pipeline", result["pipeline"])]:
        d = row["detection"]
        print(
            f"{name}: P={d['precision']} R={d['recall']} F1={d['f1']} "
            f"FP={row['false_positives']} FN={row['false_negatives']} "
            f"coordinated on genuine={row['coordinated_claims_on_genuine']} "
            f"correct={row['coordinated_claims_correct']} pack={row['benign_pack_passes']} "
            f"changed={row['risk_changed']}"
        )


if __name__ == "__main__":
    main()
