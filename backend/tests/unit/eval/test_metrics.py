"""Evaluation metrics: hand-computed expectations, including the n/a (zero denominator) cases."""

import pytest

from eval import metrics


def test_binary_counts_and_rates() -> None:
    truth = [True, True, True, False, False]
    pred = [True, True, False, True, False]

    result = metrics.binary(truth, pred)

    assert (result["tp"], result["fp"], result["fn"], result["tn"]) == (2, 1, 1, 1)
    assert result["precision"] == pytest.approx(0.6667)
    assert result["recall"] == pytest.approx(0.6667)
    assert result["f1"] == pytest.approx(0.6667)
    assert result["accuracy"] == 0.6
    assert result["n"] == 5


def test_binary_with_no_positive_prediction_has_no_precision() -> None:
    result = metrics.binary([True, False], [False, False])

    assert result["precision"] is None
    assert result["recall"] == 0.0
    assert result["f1"] == 0.0  # a positive class never predicted scores 0, not n/a


def test_f1_is_na_only_without_truth_and_prediction() -> None:
    assert metrics.f1(0.0, 0.0) == 0.0
    assert metrics.f1(None, 0.0) == 0.0
    assert metrics.f1(0.0, None) == 0.0
    assert metrics.f1(None, None) is None


def test_binary_by_group_splits_per_value() -> None:
    groups = ["en", "hi", "en", "hi"]
    result = metrics.binary_by_group(groups, [True, True, False, False], [True, False, True, False])

    assert list(result) == ["en", "hi"]
    assert result["en"]["fp"] == 1
    assert result["hi"]["fn"] == 1


def test_distribution_lists_every_level() -> None:
    result = metrics.distribution(
        ["scam", "scam", "genuine"], ["HIGH", "LOW", "LOW"], ["LOW", "MEDIUM", "HIGH"]
    )

    assert result == {
        "genuine": {"LOW": 1, "MEDIUM": 0, "HIGH": 0},
        "scam": {"LOW": 1, "MEDIUM": 0, "HIGH": 1},
    }


def test_accuracy_matches_none_with_none() -> None:
    assert metrics.accuracy(["S1", None, "S7"], ["S1", None, "S2"]) == pytest.approx(0.6667)
    assert metrics.accuracy([], []) is None


def test_set_precision_recall_per_label_and_macro() -> None:
    truth = [{"S1", "S2"}, {"S7"}, {"S6"}]
    pred = [{"S1"}, {"S7", "S2"}, {"S2"}]

    result = metrics.set_precision_recall(truth, pred, ["S1", "S2", "S7", "S8", "S6"])

    per = result["per_label"]
    assert (per["S1"]["precision"], per["S1"]["recall"]) == (1.0, 1.0)
    assert (per["S2"]["precision"], per["S2"]["recall"], per["S2"]["f1"]) == (0.0, 0.0, 0.0)
    assert per["S2"]["support"] == 1
    assert per["S2"]["predicted"] == 2
    assert per["S8"]["precision"] is None
    assert per["S8"]["recall"] is None
    assert per["S8"]["f1"] is None
    assert (per["S6"]["precision"], per["S6"]["recall"], per["S6"]["f1"]) == (None, 0.0, 0.0)
    # S8 (no truth, no prediction) has no F1; S6 (never predicted) counts as 0: (1+0+1+0)/4.
    assert result["macro_f1"] == 0.5
    assert result["micro_precision"] == 0.5  # 2 of 4 predictions
    assert result["micro_recall"] == 0.5  # 2 of 4 truths


def test_top_k_accuracy_counts_any_hit_in_the_first_k() -> None:
    truth = [["S7"], ["S4", "S6"], ["S8"]]
    ranked = [["S7", "S8"], ["S2", "S6"], ["S2", "S3"]]

    assert metrics.top_k_accuracy(truth, ranked, 1) == pytest.approx(0.3333)
    assert metrics.top_k_accuracy(truth, ranked, 2) == pytest.approx(0.6667)
    assert metrics.top_k_accuracy(truth, [[], [], []], 2) == 0.0


def test_share_true() -> None:
    assert metrics.share_true([True, True, False]) == {
        "correct": 2,
        "n": 3,
        "share": pytest.approx(0.6667),
    }
    assert metrics.share_true([])["share"] is None


def test_pairwise_precision_and_recall() -> None:
    truth = {"a": "X", "b": "X", "c": "X", "d": None, "e": "Y", "f": "Y"}
    predicted = [("a", "b"), ("c", "d"), ("e", "f")]

    result = metrics.pairwise(predicted, truth)

    # Predicted pairs: ab (hit), cd (miss), ef (hit). True pairs: ab, ac, bc, ef.
    assert result["precision"] == pytest.approx(0.6667)
    assert result["recall"] == 0.5
    assert (result["predicted_pairs"], result["true_pairs"]) == (3, 4)


def test_pairwise_with_nothing_predicted_has_no_precision() -> None:
    assert metrics.pairwise([], {"a": "X", "b": "X"})["precision"] is None


def test_percentile_interpolates_like_numpy() -> None:
    values = [1.0, 2.0, 3.0, 4.0]

    assert metrics.percentile(values, 50) == 2.5
    assert metrics.percentile(values, 95) == pytest.approx(3.85)
    assert metrics.percentile([7.0], 95) == 7.0
    assert metrics.percentile([], 50) is None
    with pytest.raises(ValueError, match="between 0 and 100"):
        metrics.percentile(values, 101)


def test_latency_summary() -> None:
    assert metrics.latency([0.2, 0.1, 0.3]) == {
        "n": 3,
        "median_s": 0.2,
        "p95_s": pytest.approx(0.29),
        "max_s": 0.3,
    }


def test_mismatched_lengths_are_rejected() -> None:
    with pytest.raises(ValueError, match="same length"):
        metrics.binary([True], [True, False])
