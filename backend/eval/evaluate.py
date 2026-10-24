"""Turn collected results into metric tables (plain dicts, ready for JSON)."""

from collections.abc import Sequence
from typing import Any

from app.corroboration.engine import SEVERITY_ORDER
from app.corroboration.templates import IDENTIFIER_REUSE_ID
from app.stages.classifier import predict_next
from app.stages.taxonomy import STAGES
from eval import metrics
from eval.baselines import lifecycle_successor, prior_only
from eval.collect import ItemResult, PrefixResult
from eval.dataset import Message
from eval.modes import Outcome

STAGE_IDS = [s.id for s in STAGES]
MESSAGE_MODES = ("A", "B", "C", "D_isolated", "D")
EXCERPT = 140


def detection(
    items: Sequence[Message], predicted: Sequence[bool], *, examples: bool = True
) -> dict[str, Any]:
    """Overall, per language and per type; false-positive and false-negative ids."""
    truth = [m.label == "scam" for m in items]
    out: dict[str, Any] = {
        "all": metrics.binary(truth, predicted),
        "by_language": metrics.binary_by_group([m.language for m in items], truth, predicted),
        "by_type": metrics.binary_by_group([m.kind for m in items], truth, predicted),
    }
    if examples:
        out["false_positives"] = [
            {"id": m.id, "type": m.kind, "text": excerpt(m.text)}
            for m, p in zip(items, predicted, strict=True)
            if p and m.label != "scam"
        ]
        out["false_negatives"] = [
            m.id for m, p in zip(items, predicted, strict=True) if m.label == "scam" and not p
        ]
    return out


def stages(items: Sequence[Message], outcomes: Sequence[Outcome]) -> dict[str, Any]:
    scams = [i for i, m in enumerate(items) if m.label == "scam"]
    current_truth = [m.current_id for m in items]
    current_pred = [o.current for o in outcomes]
    return {
        "current_accuracy_all": metrics.accuracy(current_truth, current_pred),
        "current_accuracy_scam": metrics.accuracy(
            [current_truth[i] for i in scams], [current_pred[i] for i in scams]
        ),
        "reached": metrics.set_precision_recall(
            [m.reached_ids for m in items], [o.reached for o in outcomes], STAGE_IDS
        ),
    }


def risk_distribution(items: Sequence[Message], outcomes: Sequence[Outcome]) -> dict[str, Any]:
    return metrics.distribution(
        [m.label for m in items], [o.risk for o in outcomes], SEVERITY_ORDER
    )


def claim_correct(template_id: str, item: Message) -> bool:
    """A claim is correct when its template is in the item's `true_claims`; identifier reuse is
    correct on a scam (the identifier is reused by fraud cases), wrong on a genuine message."""
    if template_id == IDENTIFIER_REUSE_ID:
        return item.label == "scam"
    return template_id in item.true_claims


def claims(results: Sequence[ItemResult]) -> dict[str, Any]:
    """Share of CONFIRMED (and, for context, INFERRED) claims that are correct; the wrong ones."""
    out: dict[str, Any] = {}
    for status in ("CONFIRMED", "INFERRED"):
        flags = []
        wrong = []
        for result in results:
            for claim in result.claims:
                if claim.status != status:
                    continue
                ok = claim_correct(claim.template_id, result.item)
                flags.append(ok)
                if not ok:
                    wrong.append({"id": result.item.id, "claim": claim.template_id})
        out[status] = {**metrics.share_true(flags), "incorrect": wrong}
    return out


def message_tables(results: Sequence[ItemResult]) -> dict[str, Any]:
    items = [r.item for r in results]
    out: dict[str, Any] = {}
    for mode in MESSAGE_MODES:
        outcomes = [r.outcomes[mode] for r in results]
        out[mode] = {
            "detection": detection(items, [o.scam for o in outcomes]),
            "risk_distribution": risk_distribution(items, outcomes),
            "stages": stages(items, outcomes),
        }
    out["D"]["claims"] = claims(results)
    out["D_isolated"]["latency"] = metrics.latency([r.seconds for r in results])
    return out


def sequence_tables(results: Sequence[PrefixResult]) -> dict[str, Any]:
    """Current stage per mode on every prefix; next stage on prefixes with a next stage, per
    mode and for the baselines (which are given the true current stage)."""
    current_truth = [r.prefix.current for r in results]
    scored = [r for r in results if r.prefix.next_stages]
    truth_next = [r.prefix.next_stages for r in scored]
    rankings: dict[str, list[list[str]]] = {
        mode: [list(r.outcomes[mode].predicted) for r in scored] for mode in ("A", "B", "C", "D")
    }
    rankings["D predictor, true current stage"] = [_system_on_truth(r) for r in scored]
    rankings["Baseline: prior only, true current stage"] = [
        list(prior_only(r.prefix.current, r.prefix.reached)) for r in scored
    ]
    rankings["Baseline: lifecycle successor, true current stage"] = [
        list(lifecycle_successor(r.prefix.current, r.prefix.reached)) for r in scored
    ]
    return {
        "prefixes": len(results),
        "next_scored": len(scored),
        "sequences": len({r.prefix.sequence_id for r in results}),
        "current_accuracy": {
            mode: metrics.accuracy(current_truth, [r.outcomes[mode].current for r in results])
            for mode in ("A", "B", "C", "D")
        },
        "next": {
            name: {
                "top1": metrics.top_k_accuracy(truth_next, ranked, 1),
                "top2": metrics.top_k_accuracy(truth_next, ranked, 2),
            }
            for name, ranked in rankings.items()
        },
    }


def _system_on_truth(result: PrefixResult) -> list[str]:
    """The system's predictor (prior and graph boosts) fed the true current stage."""
    templates = {c.template_id for c in result.captured.claims}
    predictions = predict_next(
        result.prefix.current,
        result.captured.graph_features,
        templates,
        reached=result.prefix.reached,
    )
    return [p.stage for p in predictions]


def excerpt(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= EXCERPT else flat[: EXCERPT - 1] + "…"
