"""Chunking long evidence and merging per-chunk answers."""

from app.decide.chunking import merge_answers, split_into_chunks
from app.decide.questions import FRAUD_RELATED_ID, QUESTION_SET, STAGE
from app.decide.types import Answer, Choice, Noul, Score, choice_answer, noul_answer, score_answer


def words(text: str) -> int:
    return len(text.split())


def test_text_that_fits_is_one_chunk() -> None:
    assert split_into_chunks("a b c", max_tokens=10, overlap_tokens=2, count=words) == ["a b c"]


def test_long_text_is_split_within_the_limit_with_overlap() -> None:
    lines = [f"line {i} has five words" for i in range(20)]  # 5 words each, 100 in total

    chunks = split_into_chunks("\n".join(lines), max_tokens=20, overlap_tokens=5, count=words)

    assert len(chunks) > 5
    assert all(words(chunk) <= 20 for chunk in chunks)
    joined = " ".join(chunks)
    assert all(line in joined for line in lines)


def test_overlap_repeats_the_tail_of_the_previous_chunk() -> None:
    text = "\n".join(["alpha beta", "gamma delta", "epsilon zeta", "eta theta"])

    chunks = split_into_chunks(text, max_tokens=4, overlap_tokens=2, count=words)

    assert chunks[0] == "alpha beta gamma delta"
    assert chunks[1].startswith("gamma delta")


def test_a_single_long_line_is_split_by_sentences_then_words() -> None:
    sentence = " ".join(["word"] * 30) + "."
    text = f"First short sentence. {sentence}"

    chunks = split_into_chunks(text, max_tokens=10, overlap_tokens=0, count=words)

    assert all(words(chunk) <= 10 for chunk in chunks)
    assert sum(words(chunk) for chunk in chunks) == words(text)


def _chunk(
    fraud: float, urgency: float, stage: dict[str, float], level: list[float]
) -> dict[str, Answer]:
    answers = {q.id: noul_answer(q.id, 0.1) for q in QUESTION_SET if isinstance(q, Noul)}
    answers[FRAUD_RELATED_ID] = noul_answer(FRAUD_RELATED_ID, fraud)
    answers["urgency"] = noul_answer("urgency", urgency)
    full_stage = {option: stage.get(option, 0.0) for option in STAGE.options}
    answers[STAGE.id] = choice_answer(STAGE.id, full_stage)
    answers["manipulation_intensity"] = score_answer("manipulation_intensity", level)
    return answers


def test_merge_takes_max_noul_weighted_choice_and_max_score() -> None:
    scam = _chunk(0.9, 0.2, {"S7_FINANCIAL_EXPLOITATION": 1.0}, [0, 0, 1, 0])
    chatter = _chunk(0.1, 0.8, {"benign": 1.0}, [1, 0, 0, 0])

    merged = merge_answers([scam, chatter], QUESTION_SET)

    assert merged["urgency"].probability == 0.8
    assert merged[FRAUD_RELATED_ID].probability == 0.9
    assert merged[STAGE.id].value == "S7_FINANCIAL_EXPLOITATION"
    assert merged[STAGE.id].probabilities["S7_FINANCIAL_EXPLOITATION"] == 0.9
    assert merged["manipulation_intensity"].value == 2.0


def test_merge_of_one_chunk_is_that_chunk() -> None:
    only = _chunk(0.5, 0.5, {"benign": 1.0}, [1, 0, 0, 0])

    assert merge_answers([only], QUESTION_SET) == only


def test_merge_without_fraud_question_weights_chunks_equally() -> None:
    choice = Choice(id="c", instructions="Pick.", options={"x": "x", "y": "y"})
    score = Score(id="s", instructions="Rate.", levels=["low", "high"])
    first = {"c": choice_answer("c", {"x": 1.0, "y": 0.0}), "s": score_answer("s", [1, 0])}
    second = {"c": choice_answer("c", {"x": 0.0, "y": 1.0}), "s": score_answer("s", [0, 1])}

    merged = merge_answers([first, second], [choice, score])

    assert merged["c"].probabilities == {"x": 0.5, "y": 0.5}
    assert merged["s"].value == 1.0
