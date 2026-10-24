"""Evaluation metrics as pure functions (no I/O, no app imports).

A rate whose denominator is zero is None ("n/a" in reports), never 0 or 1. Results are rounded to
four decimals so result files are stable across platforms.
"""

import math
from collections.abc import Hashable, Iterable, Mapping, Sequence
from itertools import combinations
from typing import Any, TypeVar

K = TypeVar("K", bound=Hashable)
DIGITS = 4


def ratio(numerator: float, denominator: float) -> float | None:
    """numerator / denominator, rounded; None when the denominator is zero."""
    return round(numerator / denominator, DIGITS) if denominator else None


def f1(precision: float | None, recall: float | None) -> float | None:
    """Harmonic mean. None only when both parts are n/a (no truth and no prediction). When one
    part is n/a the other is necessarily 0 (truth never predicted, or predictions with no truth),
    so F1 is 0: a stage the system never names still counts against the macro average."""
    if precision is None and recall is None:
        return None
    if precision is None or recall is None or precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), DIGITS)


def binary(y_true: Sequence[bool], y_pred: Sequence[bool]) -> dict[str, Any]:
    """Confusion matrix (positive = scam), precision, recall, F1, accuracy and support."""
    _same_length(y_true, y_pred)
    tp = sum(t and p for t, p in zip(y_true, y_pred, strict=True))
    fp = sum(p and not t for t, p in zip(y_true, y_pred, strict=True))
    fn = sum(t and not p for t, p in zip(y_true, y_pred, strict=True))
    tn = len(y_true) - tp - fp - fn
    precision, recall = ratio(tp, tp + fp), ratio(tp, tp + fn)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1(precision, recall),
        "accuracy": ratio(tp + tn, len(y_true)),
        "n": len(y_true),
    }


def binary_by_group(
    groups: Sequence[K], y_true: Sequence[bool], y_pred: Sequence[bool]
) -> dict[K, dict[str, Any]]:
    """`binary` per group value (e.g. per language), groups in sorted order."""
    _same_length(groups, y_true, y_pred)
    out: dict[K, dict[str, Any]] = {}
    for group in sorted(set(groups), key=str):
        idx = [i for i, g in enumerate(groups) if g == group]
        out[group] = binary([y_true[i] for i in idx], [y_pred[i] for i in idx])
    return out


def distribution(
    labels: Sequence[str], values: Sequence[str], order: Sequence[str]
) -> dict[str, dict[str, int]]:
    """Per label, how many items have each value (every value in `order` present, 0 if none)."""
    _same_length(labels, values)
    out: dict[str, dict[str, int]] = {}
    for label in sorted(set(labels)):
        counts = dict.fromkeys(order, 0)
        for lab, value in zip(labels, values, strict=True):
            if lab == label:
                counts[value] += 1
        out[label] = counts
    return out


def accuracy(truth: Sequence[object], predicted: Sequence[object]) -> float | None:
    """Share of exact matches (None matches None)."""
    _same_length(truth, predicted)
    return ratio(sum(t == p for t, p in zip(truth, predicted, strict=True)), len(truth))


def set_precision_recall(
    truth: Sequence[Iterable[str]], predicted: Sequence[Iterable[str]], labels: Sequence[str]
) -> dict[str, Any]:
    """Per label, precision and recall of membership ("stage reached") over items, plus the
    macro F1 over labels with a defined F1 and the micro precision, recall and F1."""
    _same_length(truth, predicted)
    truth_sets, pred_sets = [set(t) for t in truth], [set(p) for p in predicted]
    per_label: dict[str, dict[str, Any]] = {}
    total_tp = total_fp = total_fn = 0
    for label in labels:
        tp = sum(label in t and label in p for t, p in zip(truth_sets, pred_sets, strict=True))
        fp = sum(label in p and label not in t for t, p in zip(truth_sets, pred_sets, strict=True))
        fn = sum(label in t and label not in p for t, p in zip(truth_sets, pred_sets, strict=True))
        precision, recall = ratio(tp, tp + fp), ratio(tp, tp + fn)
        per_label[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1(precision, recall),
            "support": tp + fn,
            "predicted": tp + fp,
        }
        total_tp, total_fp, total_fn = total_tp + tp, total_fp + fp, total_fn + fn
    defined = [m["f1"] for m in per_label.values() if m["f1"] is not None]
    micro_p, micro_r = ratio(total_tp, total_tp + total_fp), ratio(total_tp, total_tp + total_fn)
    return {
        "per_label": per_label,
        "macro_f1": ratio(sum(defined), len(defined)),
        "micro_precision": micro_p,
        "micro_recall": micro_r,
        "micro_f1": f1(micro_p, micro_r),
    }


def top_k_accuracy(
    truth: Sequence[Iterable[str]], ranked: Sequence[Sequence[str]], k: int
) -> float | None:
    """Share of items where any of the first k predictions is in the item's truth set."""
    _same_length(truth, ranked)
    hits = sum(bool(set(t) & set(r[:k])) for t, r in zip(truth, ranked, strict=True))
    return ratio(hits, len(truth))


def share_true(flags: Sequence[bool]) -> dict[str, Any]:
    """How many of `flags` are true, of how many, and the share (None when empty)."""
    return {"correct": sum(flags), "n": len(flags), "share": ratio(sum(flags), len(flags))}


def pairwise(predicted: Iterable[Sequence[str]], truth: Mapping[str, str | None]) -> dict[str, Any]:
    """Pairwise precision and recall of a grouping against planted groups (`truth`: item ->
    group, None for an item in no group). A pair is positive when both items share a group."""
    predicted_pairs = {frozenset(p) for group in predicted for p in combinations(group, 2)}
    planted: dict[str, list[str]] = {}
    for item, group in truth.items():
        if group is not None:
            planted.setdefault(group, []).append(item)
    truth_pairs = {frozenset(p) for group in planted.values() for p in combinations(group, 2)}
    hits = len(predicted_pairs & truth_pairs)
    precision, recall = ratio(hits, len(predicted_pairs)), ratio(hits, len(truth_pairs))
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1(precision, recall),
        "predicted_pairs": len(predicted_pairs),
        "true_pairs": len(truth_pairs),
    }


def percentile(values: Sequence[float], q: float) -> float | None:
    """The q-th percentile (0 to 100) with linear interpolation between ranks (numpy's default)."""
    if not values:
        return None
    if not 0 <= q <= 100:
        raise ValueError("q must be between 0 and 100")
    ordered = sorted(values)
    position = (len(ordered) - 1) * q / 100
    low, high = math.floor(position), math.ceil(position)
    value = ordered[low] + (ordered[high] - ordered[low]) * (position - low)
    return round(value, DIGITS)


def latency(seconds: Sequence[float]) -> dict[str, Any]:
    """Median, p95 and maximum seconds per investigation."""
    return {
        "n": len(seconds),
        "median_s": percentile(seconds, 50),
        "p95_s": percentile(seconds, 95),
        "max_s": round(max(seconds), DIGITS) if seconds else None,
    }


def _same_length(*sequences: Sequence[Any]) -> None:
    if len({len(s) for s in sequences}) > 1:
        raise ValueError("sequences must have the same length")
