"""Read the latest evaluation results written by `just eval` (`summary.json`, `latency.json`).

Read-only: the app never runs the evaluation and never imports the `eval` package; it only reads
the result files, so the page shows exactly what the committed run produced.
"""

import json
from pathlib import Path
from typing import Any

from app.core.errors import NotFound

SUMMARY_FILE = "summary.json"
LATENCY_FILE = "latency.json"
RISK_LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
CAMPAIGN_VARIANTS = {
    "with_label_propagation": "With label propagation",
    "without_label_propagation": "Without label propagation",
}


class EvaluationService:
    def __init__(self, results_dir: Path) -> None:
        self._dir = results_dir

    def latest(self) -> dict[str, Any]:
        """The headline table and chart series of the latest run.

        Raises NotFound when no run has been written (or its files cannot be read).
        """
        summary = self._read(SUMMARY_FILE)
        if summary is None:
            raise NotFound("No evaluation results yet. Run `just eval` to create them.")
        latency = self._read(LATENCY_FILE) or {}
        try:
            return _view(summary, latency)
        except (KeyError, TypeError) as exc:
            raise NotFound("The evaluation results are incomplete. Run `just eval` again.") from exc

    def _read(self, name: str) -> dict[str, Any] | None:
        try:
            data: dict[str, Any] = json.loads((self._dir / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data


def _view(summary: dict[str, Any], latency: dict[str, Any]) -> dict[str, Any]:
    meta, full = summary["meta"], summary["messages"]["D"]
    sequences = summary.get("sequences") or {}
    uci = summary.get("uci") or {}
    stages = full["stages"]["reached"]["per_label"]
    return {
        "split": meta["split"],
        "seed": meta["seed"],
        "messages": meta["messages"],
        "scam": meta["scam"],
        "genuine": meta["genuine"],
        "sequences": sequences.get("sequences"),
        "prefixes": sequences.get("prefixes"),
        "uci_test_messages": (uci.get("test") or {}).get("n"),
        "headline": summary["headline"],
        "risk": [
            {"label": label, **{level.lower(): counts[level] for level in RISK_LEVELS}}
            for label, counts in full["risk_distribution"].items()
        ],
        "stages": [
            {
                "stage": stage,
                "precision": score["precision"],
                "recall": score["recall"],
                "f1": score["f1"],
                "support": score["support"],
            }
            for stage, score in stages.items()
        ],
        "next_stage": [
            {"name": name, "top1": score["top1"], "top2": score["top2"]}
            for name, score in (sequences.get("next") or {}).items()
        ],
        "campaigns": [
            {
                "variant": label,
                "precision": summary["campaigns"][key]["precision"],
                "recall": summary["campaigns"][key]["recall"],
            }
            for key, label in CAMPAIGN_VARIANTS.items()
            if key in (summary.get("campaigns") or {})
        ],
        "latency_median_s": latency.get("median_s"),
        "latency_p95_s": latency.get("p95_s"),
        "notes": list(summary.get("notes", [])),
    }
