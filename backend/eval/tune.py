"""Stage-configuration examination on the DEV split only (QA-29; docs/EVALUATION.md, section 7).

Runs the dev messages twice (threat intelligence from fixtures, and unreachable), then re-scores
the full system's stages under candidate configurations from the captured hints and claims,
without re-running the pipeline. Never reads the test split.

    uv run python -m eval.tune      (writes eval/results/dev/stage_tuning.json)
"""

import asyncio
import logging
import shutil
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import structlog

from app.core.schemas import StageAssessment
from app.stages.classifier import StageConfig, StagedClaim, classify, load_config
from eval import metrics
from eval.collect import ItemResult, run_messages
from eval.dataset import messages_in
from eval.evaluate import STAGE_IDS
from eval.harness import Captured, ThreatIntelMode
from eval.outputs import write_json
from eval.ti import load_listing, write_fixtures

OUT = Path(__file__).with_name("results") / "dev" / "stage_tuning.json"
S3 = "S3_PHISHING_DELIVERY"
LOOKALIKE = "brand_lookalike"

Scorer = Callable[[Captured], StageAssessment]


def staged_claims(captured: Captured) -> list[StagedClaim]:
    """The claims the classifier sees, as the classify_stage node builds them."""
    return [
        StagedClaim(
            stage=c.stage,
            status=c.status,
            confidence=c.confidence,
            artifact_ids=[s.artifact_id for s in c.supports],
            statement=c.statement,
        )
        for c in captured.claims
        if c.stage
    ]


def with_config(config: StageConfig) -> Scorer:
    return lambda c: classify(c.hints, staged_claims(c), config)


def s3_hint_weight(base: StageConfig, weight: float) -> Scorer:
    """S3 hints weighted `weight` instead of the global hint weight."""
    return with_config(base.model_copy(update={"stage_hint_weights": {S3: weight}}))


def lookalike_supports_s3(base: StageConfig) -> Scorer:
    """A brand look-alike claim also counts towards S3 (the look-alike link was delivered)."""

    def score(c: Captured) -> StageAssessment:
        claims = staged_claims(c)
        extra = [
            claim.model_copy(update={"stage": S3})
            for claim, draft in zip(claims, [d for d in c.claims if d.stage], strict=True)
            if draft.template_id == LOOKALIKE
        ]
        return classify(c.hints, [*claims, *extra], base)

    return score


def candidates(adopted: StageConfig) -> dict[str, Scorer]:
    """The candidates, built on the configuration before QA-29 (no per-stage hint weights)."""
    base = adopted.model_copy(update={"stage_hint_weights": {}})
    return {
        "before (hint_weight 0.6, threshold 0.5)": with_config(base),
        "global hint_weight 0.67": with_config(base.model_copy(update={"hint_weight": 0.67})),
        "reached_threshold 0.45": with_config(base.model_copy(update={"reached_threshold": 0.45})),
        "S3 hint weight 0.7": s3_hint_weight(base, 0.7),
        "S3 hint weight 0.8": s3_hint_weight(base, 0.8),
        "brand look-alike claim also counts for S3": lookalike_supports_s3(base),
        "adopted (stages/config.yaml)": with_config(adopted),
    }


def score(results: Sequence[ItemResult], scorer: Scorer) -> dict[str, Any]:
    items = [r.item for r in results]
    assessments = [scorer(r.isolated) for r in results]
    scams = [i for i, m in enumerate(items) if m.label == "scam"]
    reached = metrics.set_precision_recall(
        [m.reached_ids for m in items], [a.reached for a in assessments], STAGE_IDS
    )
    lookalike_ids = [
        r.item.id for r in results if any(d.template_id == LOOKALIKE for d in r.isolated.claims)
    ]
    return {
        "reached_macro_f1": reached["macro_f1"],
        "reached_micro_f1": reached["micro_f1"],
        "per_stage_f1": {s[:2]: m["f1"] for s, m in reached["per_label"].items()},
        "s3": reached["per_label"][S3],
        "current_accuracy_scam": metrics.accuracy(
            [items[i].current_id for i in scams], [assessments[i].current for i in scams]
        ),
        "genuine_with_a_stage": sum(
            bool(a.reached) for m, a in zip(items, assessments, strict=True) if m.label != "scam"
        ),
        "lookalike_items_reaching_s3": {
            m.id: S3 in a.reached
            for m, a in zip(items, assessments, strict=True)
            if m.id in lookalike_ids
        },
    }


async def tune() -> dict[str, Any]:
    base = load_config()
    items = messages_in("dev")
    work = Path(tempfile.mkdtemp(prefix="vx-tune-"))
    try:
        fixtures = write_fixtures(load_listing(), work / "ti")
        out: dict[str, Any] = {"split": "dev", "messages": len(items), "conditions": {}}
        conditions: tuple[ThreatIntelMode, ...] = ("fixtures", "unreachable")
        for condition in conditions:
            results = await run_messages(
                items, work / condition, fixtures, threat_intel=condition, shared=False
            )
            out["conditions"][condition] = {
                name: score(results, scorer) for name, scorer in candidates(base).items()
            }
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> None:
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    result = asyncio.run(tune())
    write_json(OUT, result)
    for condition, table in result["conditions"].items():
        for name, row in table.items():
            print(
                f"[{condition}] {name}: macroF1={row['reached_macro_f1']} "
                f"S3 P={row['s3']['precision']} R={row['s3']['recall']} "
                f"cur={row['current_accuracy_scam']} genuine_staged={row['genuine_with_a_stage']} "
                f"lookalike->S3={row['lookalike_items_reaching_s3']} f1={row['per_stage_f1']}"
            )


if __name__ == "__main__":
    main()
