"""Calibration maths: Platt-style bias and temperature, applied only to the fitted model."""

import json
import math
from pathlib import Path

import pytest

from app.decide.calibration import (
    Calibration,
    CalibrationFile,
    QuestionCalibration,
    calibrate,
)
from app.decide.types import choice_answer, noul_answer, score_answer

MODEL = "convaiinnovations/laya-multilingual"
REVISION = "e4e9ddf21a7b1903b7acffd8814ad4307bf63a67"


def _sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def _logit(p: float) -> float:
    return math.log(p / (1 - p))


def test_identity_parameters_leave_probabilities_unchanged() -> None:
    answer = noul_answer("urgency", 0.8)

    result = calibrate(answer, QuestionCalibration())

    assert result.probability == pytest.approx(0.8, abs=1e-4)
    assert result.calibrated is True


@pytest.mark.parametrize(
    ("p", "temperature", "bias"),
    [(0.8, 2.0, 0.0), (0.01, 1.0, 2.5), (0.6, 0.5, -1.0)],
)
def test_noul_is_sigmoid_of_scaled_logit_plus_bias(
    p: float, temperature: float, bias: float
) -> None:
    params = QuestionCalibration(temperature=temperature, bias=bias)

    result = calibrate(noul_answer("q", p), params)

    expected = _sigmoid(_logit(p) / temperature + bias)
    assert result.probability == pytest.approx(expected, abs=1e-4)
    assert result.probabilities["false"] == pytest.approx(1 - expected, abs=1e-4)


def test_positive_bias_fixes_low_recall() -> None:
    """The failure mode the skill warns about: raw P(true) far below any threshold."""
    raw = noul_answer("requests_otp_or_password", 0.05)

    result = calibrate(raw, QuestionCalibration(bias=3.5))

    assert raw.probability < 0.5 < result.probability


def test_choice_temperature_flattens_and_option_bias_shifts() -> None:
    answer = choice_answer("stage", {"a": 0.7, "b": 0.2, "c": 0.1})

    flat = calibrate(answer, QuestionCalibration(temperature=2.0))
    weights = [0.7**0.5, 0.2**0.5, 0.1**0.5]
    for key, weight in zip("abc", weights, strict=True):
        assert flat.probabilities[key] == pytest.approx(weight / sum(weights), abs=1e-3)

    shifted = calibrate(answer, QuestionCalibration(option_bias={"b": 2.0}))
    assert shifted.value == "b"


def test_score_calibration_keeps_level_order() -> None:
    answer = score_answer("manipulation_intensity", [0.1, 0.6, 0.2, 0.1])

    result = calibrate(answer, QuestionCalibration(temperature=0.5))

    assert list(result.probabilities) == ["0", "1", "2", "3"]
    assert result.probabilities["1"] > answer.probabilities["1"]
    assert sum(result.probabilities.values()) == pytest.approx(1.0)


def _fitted(**questions: QuestionCalibration) -> Calibration:
    return Calibration(
        CalibrationFile(version="cal-1", model=MODEL, revision=REVISION, questions=questions)
    )


def test_applies_only_to_the_model_and_revision_it_was_fitted_for() -> None:
    calibration = _fitted(urgency=QuestionCalibration(bias=2.0))
    answer = noul_answer("urgency", 0.3)

    assert calibration.version_for(MODEL, REVISION) == "cal-1"
    assert calibration.apply(answer, MODEL, REVISION).probability > 0.3
    assert calibration.version_for(MODEL, "other-revision") is None
    assert calibration.apply(answer, MODEL, "other-revision") == answer
    assert calibration.apply(answer, "rules-v1", None) == answer


def test_questions_without_parameters_are_unchanged() -> None:
    calibration = _fitted(urgency=QuestionCalibration(bias=2.0))
    answer = noul_answer("unrealistic_offer", 0.3)

    assert calibration.apply(answer, MODEL, REVISION) == answer


def test_missing_or_malformed_file_gives_identity(tmp_path: Path) -> None:
    assert Calibration.load(tmp_path / "absent.json").version_for(MODEL, REVISION) is None

    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert Calibration.load(broken).version_for(MODEL, REVISION) is None


def test_file_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "calibration.json"
    path.write_text(
        json.dumps(
            {
                "version": "cal-2",
                "model": MODEL,
                "revision": REVISION,
                "dataset_sha256": "a" * 64,
                "questions": {"urgency": {"temperature": 1.5, "bias": -0.5}},
            }
        ),
        encoding="utf-8",
    )

    calibration = Calibration.load(path)

    assert calibration.version_for(MODEL, REVISION) == "cal-2"
    result = calibration.apply(noul_answer("urgency", 0.9), MODEL, REVISION)
    assert result.probability == pytest.approx(_sigmoid(_logit(0.9) / 1.5 - 0.5), abs=1e-4)
