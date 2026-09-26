"""Typed questions and answers of the decision layer (Jev-compatible shapes).

A question is a `Choice` (pick one option), a `Score` (ordered levels) or a `Noul` (a yes/no
statement answered with P(true)). Every backend answers with the same `Answer` model, so rules,
Laya and the LLM are interchangeable behind `DecisionBackend`.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

QuestionKind = Literal["choice", "score", "noul"]
BackendName = Literal["laya", "rules", "llm"]

INSTRUCTIONS_MAX_LENGTH = 300


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Choice(_Frozen):
    """Pick exactly one option. `options` maps option id -> short description."""

    kind: Literal["choice"] = "choice"
    id: str
    instructions: str = Field(max_length=INSTRUCTIONS_MAX_LENGTH)
    options: dict[str, str] = Field(min_length=2)


class Score(_Frozen):
    """Ordered levels, lowest first. The answer is the expected level (0 .. len(levels) - 1)."""

    kind: Literal["score"] = "score"
    id: str
    instructions: str = Field(max_length=INSTRUCTIONS_MAX_LENGTH)
    levels: list[str] = Field(min_length=2)


class Noul(_Frozen):
    """A statement phrased positively; the answer is the probability that it is true."""

    kind: Literal["noul"] = "noul"
    id: str
    instructions: str = Field(max_length=INSTRUCTIONS_MAX_LENGTH)


Question = Annotated[Choice | Score | Noul, Field(discriminator="kind")]


class Answer(_Frozen):
    """One typed answer.

    `probabilities` is keyed by option id (choice), by level index as a string (score) or by
    "true"/"false" (noul), and always sums to 1. `value` is the chosen option, the expected
    level or P(true). `self_reported` marks probabilities an LLM wrote as text rather than
    model outputs; `calibrated` marks answers that went through `Calibration`.
    """

    question_id: str
    kind: QuestionKind
    value: str | float
    probabilities: dict[str, float]
    self_reported: bool = False
    calibrated: bool = False

    @model_validator(mode="after")
    def _check_shape(self) -> "Answer":
        if not self.probabilities:
            raise ValueError("probabilities must not be empty")
        if any(p < 0 or p > 1 for p in self.probabilities.values()):
            raise ValueError("probabilities must lie in [0, 1]")
        if abs(sum(self.probabilities.values()) - 1) > 1e-3:
            raise ValueError("probabilities must sum to 1")
        if self.kind == "choice" and not isinstance(self.value, str):
            raise ValueError("a choice answer's value is the option id")
        if self.kind != "choice" and not isinstance(self.value, float):
            raise ValueError("score and noul answers have a numeric value")
        return self

    @property
    def probability(self) -> float:
        """P(true) for a noul, probability of the chosen option for a choice, max for a score."""
        if self.kind == "noul":
            return self.probabilities["true"]
        if self.kind == "choice":
            return self.probabilities[str(self.value)]
        return max(self.probabilities.values())


class DecisionResult(_Frozen):
    """All answers for one state, with provenance of how they were produced.

    `fallback_from` names the configured backend when it failed and rules answered instead.
    """

    backend: BackendName
    model: str | None = None
    revision: str | None = None
    calibration_version: str | None = None
    answers: dict[str, Answer]
    chunks: int = 1
    latency_ms: float = 0.0
    cache_hit: bool = False
    fallback_from: BackendName | None = None


def noul_answer(question_id: str, p_true: float, *, self_reported: bool = False) -> Answer:
    """Build a noul answer from P(true), clamped to [0, 1]."""
    p = min(1.0, max(0.0, float(p_true)))
    return Answer(
        question_id=question_id,
        kind="noul",
        value=round(p, 4),
        probabilities={"true": round(p, 4), "false": round(1 - p, 4)},
        self_reported=self_reported,
    )


def choice_answer(
    question_id: str, probabilities: dict[str, float], *, self_reported: bool = False
) -> Answer:
    """Build a choice answer from (possibly unnormalised) non-negative option weights."""
    normalised = normalise(probabilities)
    best = max(normalised, key=lambda option: normalised[option])
    return Answer(
        question_id=question_id,
        kind="choice",
        value=best,
        probabilities=normalised,
        self_reported=self_reported,
    )


def score_answer(
    question_id: str, probabilities: list[float], *, self_reported: bool = False
) -> Answer:
    """Build a score answer from per-level weights; `value` is the expected level."""
    normalised = normalise({str(i): p for i, p in enumerate(probabilities)})
    expected = sum(int(level) * p for level, p in normalised.items())
    return Answer(
        question_id=question_id,
        kind="score",
        value=round(expected, 4),
        probabilities=normalised,
        self_reported=self_reported,
    )


def normalise(weights: dict[str, float]) -> dict[str, float]:
    """Scale non-negative weights to sum to 1 (uniform when all are zero), rounded to 4 places.

    Rounding error is folded into the largest entry so the result still sums to exactly 1.
    """
    clean = {key: max(0.0, float(value)) for key, value in weights.items()}
    total = sum(clean.values())
    if total <= 0:
        clean = dict.fromkeys(clean, 1.0)
        total = float(len(clean))
    rounded = {key: round(value / total, 4) for key, value in clean.items()}
    top = max(rounded, key=lambda key: rounded[key])
    rounded[top] = round(rounded[top] + 1 - sum(rounded.values()), 4)
    return rounded
