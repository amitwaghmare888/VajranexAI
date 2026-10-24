"""The headline table and the result files (JSON and CSV), written deterministically."""

import csv
import json
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from eval.collect import ItemResult, PrefixResult
from eval.evaluate import claim_correct, excerpt
from eval.modes import MODE_NAMES


def headline(summary: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per mode (A to D) and baseline: every headline metric side by side."""
    messages = summary["messages"]
    sequences = summary.get("sequences") or {}
    uci = summary.get("uci") or {}
    rows = []
    for mode in ("A", "B", "C", "D_isolated", "D"):
        table = messages[mode]
        detection = table["detection"]["all"]
        seq_mode = "D" if mode == "D_isolated" else mode
        claims = table.get("claims", {}).get("CONFIRMED", {})
        rows.append(
            {
                "key": mode,
                "name": MODE_NAMES[mode],
                "precision": detection["precision"],
                "recall": detection["recall"],
                "f1": detection["f1"],
                "accuracy": detection["accuracy"],
                "current_stage_accuracy": table["stages"]["current_accuracy_scam"],
                "reached_macro_f1": table["stages"]["reached"]["macro_f1"],
                "next_top1": sequences.get("next", {}).get(seq_mode, {}).get("top1"),
                "next_top2": sequences.get("next", {}).get(seq_mode, {}).get("top2"),
                "confirmed_correct": claims.get("share"),
                "uci_f1": uci.get("system", {}).get(seq_mode, {}).get("all", {}).get("f1"),
            }
        )
    for key, name in (
        ("keyword", "Baseline: keyword filter"),
        ("naive_bayes", "Baseline: Naive Bayes (UCI dev)"),
    ):
        hand = summary.get("baselines", {}).get(key)
        if hand is None:
            continue
        rows.append(
            {
                "key": key,
                "name": name,
                "precision": hand["all"]["precision"],
                "recall": hand["all"]["recall"],
                "f1": hand["all"]["f1"],
                "accuracy": hand["all"]["accuracy"],
                "current_stage_accuracy": None,
                "reached_macro_f1": None,
                "next_top1": None,
                "next_top2": None,
                "confirmed_correct": None,
                "uci_f1": uci.get("baselines", {}).get(key, {}).get("f1"),
            }
        )
    return rows


def write_json(path: Path, data: Any) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8", newline="\n")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _cell(v) for k, v in row.items()})


def item_rows(results: Iterable[ItemResult], split: dict[str, str]) -> list[dict[str, Any]]:
    """One row per message and mode: truth next to the answer."""
    rows = []
    for r in results:
        m = r.item
        for mode, o in r.outcomes.items():
            rows.append(
                {
                    "id": m.id,
                    "split": split[m.id],
                    "mode": mode,
                    "label": m.label,
                    "language": m.language,
                    "type": m.kind,
                    "risk": o.risk,
                    "predicted_scam": o.scam,
                    "correct": o.scam == (m.label == "scam"),
                    "true_current": m.current_id,
                    "current": o.current,
                    "true_reached": m.reached_ids,
                    "reached": o.reached,
                    "predicted_next": o.predicted,
                }
            )
    return rows


def claim_rows(results: Iterable[ItemResult]) -> list[dict[str, Any]]:
    return [
        {
            "id": r.item.id,
            "label": r.item.label,
            "template": c.template_id,
            "status": c.status,
            "confidence": c.confidence,
            "families": sorted({s.family for s in c.supports}),
            "correct": claim_correct(c.template_id, r.item),
            "statement": c.statement,
        }
        for r in results
        for c in r.claims
    ]


def prefix_rows(results: Iterable[PrefixResult]) -> list[dict[str, Any]]:
    rows = []
    for r in results:
        p = r.prefix
        for mode, o in r.outcomes.items():
            rows.append(
                {
                    "sequence": p.sequence_id,
                    "k": p.k,
                    "mode": mode,
                    "true_current": p.current,
                    "current": o.current,
                    "true_next": p.next_stages,
                    "predicted_next": o.predicted,
                    "last_message": excerpt(p.chat.splitlines()[-1]),
                }
            )
    return rows


def _cell(value: Any) -> Any:
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    if value is None:
        return ""
    return value
