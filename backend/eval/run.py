"""Run the whole evaluation offline and write `eval/results/` (docs/EVALUATION.md).

    uv run --group eval python -m eval.run                # test split, everything (just eval)
    uv run --group eval python -m eval.run --split dev    # dev split only (tuning evidence)
    uv run python -m eval.run --tiny --out <dir>          # smoke test: 4 messages, 1 sequence

Sections whose inputs are missing (the UCI download, the eval dependency group) are recorded as
not run, with the reason; everything else still runs.
"""

import argparse
import asyncio
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import structlog

from app.campaigns.detection import CaseProfile, detect, load_config
from eval import baselines, charts, evaluate, metrics, outputs, uci
from eval.collect import ItemResult, PrefixResult, run_messages, run_prefixes, run_sms
from eval.dataset import (
    MESSAGES_FILE,
    SEED,
    SEQUENCES_FILE,
    SPLIT_FILE,
    TI_LISTING_FILE,
    Message,
    Split,
    file_sha256,
    load_sequences,
    load_split,
    messages_in,
)
from eval.sequences import prefixes
from eval.ti import load_listing, write_fixtures

RESULTS = Path(__file__).with_name("results")
NOT_RUN = "not run"
VERSION_NOTE = (
    "Evaluation v2 (after EVAL-1): the decision-layer rule was chosen on the dev split after the "
    "v1 test results had been seen; v1 is kept in eval/results/v1 (docs/EVALUATION.md, section 14)"
)


def main(argv: list[str] | None = None) -> int:
    # Before numpy loads (scikit-learn and matplotlib import it lazily): OpenBLAS reserves a
    # buffer per thread at import and can fail to allocate them on a laptop; one thread is
    # plenty for a small Naive Bayes, and results do not depend on it.
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(name, "1")
    args = _parser().parse_args(argv)
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))
    out = Path(args.out) if args.out else RESULTS / ("dev" if args.split == "dev" else "")
    out.mkdir(parents=True, exist_ok=True)
    summary = asyncio.run(
        evaluate_all(args.split, out, tiny=args.tiny, uci_enabled=not args.no_uci)
    )
    _print_headline(summary)
    return 0


async def evaluate_all(split: Split, out: Path, *, tiny: bool, uci_enabled: bool) -> dict[str, Any]:
    """Run every section for `split` and write the result files into `out` (which exists)."""
    work = Path(tempfile.mkdtemp(prefix="vx-eval-"))
    try:
        fixtures = write_fixtures(load_listing(), work / "ti")
        # The smoke sample always comes from dev, so a smoke run never looks at test items.
        items = _tiny(messages_in("dev")) if tiny else messages_in(split)
        results = await run_messages(items, work, fixtures, progress=_log)
        summary: dict[str, Any] = {"meta": _meta(split, items, tiny), "notes": [VERSION_NOTE]}
        summary["messages"] = evaluate.message_tables(results)
        latency = summary["messages"]["D_isolated"].pop("latency")
        prefix_results: list[PrefixResult] = []
        if split == "test":
            sequences = load_sequences()[:1] if tiny else load_sequences()
            points = [p for s in sequences for p in prefixes(s)]
            prefix_results = await run_prefixes(points, work, fixtures, _log)
            summary["sequences"] = evaluate.sequence_tables(prefix_results)
            summary["campaigns"] = campaigns()
            keyword = baselines.keyword_flags([m.text for m in items])
            summary["baselines"] = {"keyword": evaluate.detection(items, keyword, examples=False)}
            summary["uci"] = await _uci(
                items, work, fixtures, summary, enabled=uci_enabled and not tiny
            )
        summary["headline"] = outputs.headline(summary)
        _write(out, summary, results, prefix_results, latency)
        return summary
    finally:
        shutil.rmtree(work, ignore_errors=True)


def campaigns() -> dict[str, Any]:
    """Pairwise precision and recall on the golden campaign fixtures, with and without label
    propagation (a component is never split when `max_component_size` exceeds the case count)."""
    from tests.golden.campaigns.fixtures import ALL_CASES

    profiles = [CaseProfile(c.case_id, c.risk, frozenset(c.identifiers), c.text) for c in ALL_CASES]
    truth = {c.case_id: c.truth for c in ALL_CASES}
    config = load_config()
    no_split = config.model_copy(update={"max_component_size": len(ALL_CASES) + 1})
    return {
        "cases": len(ALL_CASES),
        "with_label_propagation": metrics.pairwise(
            [g.case_ids for g in detect(profiles, config)], truth
        ),
        "without_label_propagation": metrics.pairwise(
            [g.case_ids for g in detect(profiles, no_split)], truth
        ),
    }


async def _uci(
    items: list[Message], work: Path, fixtures: Path, summary: dict[str, Any], *, enabled: bool
) -> dict[str, Any]:
    if not enabled:
        return {"status": NOT_RUN, "reason": "disabled for this run"}
    if not uci.available():
        reason = "UCI SMS Spam Collection not downloaded: run `just eval-data`"
        summary["notes"].append(reason)
        return {"status": NOT_RUN, "reason": reason}
    dev, test = uci.split(uci.load())
    truth = [s.spam for s in test]
    section: dict[str, Any] = {
        "status": "run",
        "sha256": uci.checksum(),
        "dev": {"n": len(dev), "spam": sum(s.spam for s in dev)},
        "test": {"n": len(test), "spam": sum(truth)},
        "baselines": {
            "keyword": metrics.binary(truth, baselines.keyword_flags([s.text for s in test]))
        },
    }
    if baselines.sklearn_available():
        model = baselines.NaiveBayes().fit([s.text for s in dev], [s.spam for s in dev])
        section["baselines"]["naive_bayes"] = metrics.binary(
            truth, model.predict([s.text for s in test])
        )
        summary["baselines"]["naive_bayes"] = evaluate.detection(
            items, model.predict([m.text for m in items]), examples=False
        )
    else:
        summary["notes"].append("scikit-learn missing: Naive Bayes not run (uv sync --group eval)")
    sms_results = await run_sms(test, work, fixtures, _log)
    section["system"] = {
        mode: {"all": metrics.binary(truth, [r.outcomes[mode].scam for r in sms_results])}
        for mode in ("A", "B", "C", "D")
    }
    return section


def _write(
    out: Path,
    summary: dict[str, Any],
    results: list[ItemResult],
    prefix_results: list[PrefixResult],
    latency: dict[str, Any],
) -> None:
    assignment = load_split()
    outputs.write_json(out / "latency.json", latency)
    outputs.write_csv(out / "headline.csv", summary["headline"])
    outputs.write_csv(out / "items.csv", outputs.item_rows(results, dict(assignment)))
    outputs.write_csv(out / "claims.csv", outputs.claim_rows(results))
    if prefix_results:
        outputs.write_csv(out / "sequences.csv", outputs.prefix_rows(prefix_results))
    if charts.available():
        summary["charts"] = charts.draw_all(summary, summary["headline"], out / "charts")
    else:
        summary["notes"].append("matplotlib missing: charts not drawn (uv sync --group eval)")
    outputs.write_json(out / "summary.json", summary)


def _meta(split: Split, items: list[Message], tiny: bool) -> dict[str, Any]:
    return {
        "split": split,
        "tiny_sample": tiny,
        "seed": SEED,
        "messages": len(items),
        "scam": sum(m.label == "scam" for m in items),
        "genuine": sum(m.label == "genuine" for m in items),
        "offline": "rules decision backend, LLM off, threat intelligence from fixtures",
        "data_sha256": {
            path.name: file_sha256(path)
            for path in (MESSAGES_FILE, SEQUENCES_FILE, SPLIT_FILE, TI_LISTING_FILE)
        },
    }


def _tiny(items: list[Message]) -> list[Message]:
    scams = [m for m in items if m.label == "scam"][:2]
    genuine = [m for m in items if m.label == "genuine"][:2]
    return scams + genuine


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def _print_headline(summary: dict[str, Any]) -> None:
    for row in summary["headline"]:
        cells = ", ".join(f"{k}={v}" for k, v in row.items() if k not in ("key", "name"))
        _log(f"{row['name']}: {cells}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VAJRANEX evaluation (offline)")
    parser.add_argument("--split", choices=["test", "dev"], default="test")
    parser.add_argument("--out", help="output folder (default eval/results, or eval/results/dev)")
    parser.add_argument("--tiny", action="store_true", help="smoke run: 4 messages, 1 sequence")
    parser.add_argument("--no-uci", action="store_true", help="skip the UCI section")
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
