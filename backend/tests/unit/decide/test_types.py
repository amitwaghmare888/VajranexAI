"""Answer invariants and the question set's shape."""

import pytest
from pydantic import ValidationError

from app.decide.questions import NOUL_IDS, QUESTION_SET, STAGE
from app.decide.types import Answer, choice_answer, normalise, noul_answer, score_answer


def test_normalise_sums_to_exactly_one_and_handles_all_zero() -> None:
    assert sum(normalise({"a": 1, "b": 1, "c": 1}).values()) == pytest.approx(1.0, abs=1e-9)
    assert normalise({"a": 0, "b": 0}) == {"a": 0.5, "b": 0.5}
    assert normalise({"a": -3, "b": 1}) == {"a": 0.0, "b": 1.0}


def test_builders_produce_consistent_answers() -> None:
    noul = noul_answer("urgency", 1.4)
    assert noul.probabilities == {"true": 1.0, "false": 0.0}

    choice = choice_answer("stage", {"x": 3, "y": 1})
    assert (choice.value, choice.probability) == ("x", 0.75)

    score = score_answer("s", [0, 0, 1, 0])
    assert (score.value, score.probability) == (2.0, 1.0)


def test_answers_reject_probabilities_that_do_not_sum_to_one() -> None:
    with pytest.raises(ValidationError):
        Answer(question_id="q", kind="noul", value=0.5, probabilities={"true": 0.5, "false": 0.2})


def test_question_set_has_ten_stage_options_nine_nouls_and_one_score() -> None:
    assert len(STAGE.options) == 10
    assert len(NOUL_IDS) == 9
    assert [q.kind for q in QUESTION_SET].count("score") == 1
    for question in QUESTION_SET:
        lowered = question.instructions.lower()
        if question.kind == "noul":
            assert not lowered.endswith("?"), question.id
            assert " not " not in lowered, question.id
