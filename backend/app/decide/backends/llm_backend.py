"""LLM decision backend: typed answers as structured output through OmniRoute.

Uses free-tier quota and its probabilities are self-reported text, not model outputs, so every
answer is marked `self_reported=True`. Selected with DECIDE_BACKEND=llm; mainly a comparison
baseline for the evaluation (rules vs Laya vs LLM).
"""

from collections.abc import Sequence

from pydantic import BaseModel, Field

from app.decide.base import DecisionBackendError
from app.decide.types import (
    Answer,
    BackendName,
    Choice,
    Noul,
    Question,
    Score,
    choice_answer,
    noul_answer,
    score_answer,
)
from app.infra.llm import LlmClient

TASK_HEADER = (
    "Answer every question below about the evidence text. Give probabilities between 0 and 1. "
    "Use exactly the question ids and option keys shown."
)


class LlmDecisionOut(BaseModel):
    """What the LLM must return. Keys are question ids."""

    nouls: dict[str, float] = Field(
        default_factory=dict, description="question id -> probability that the statement is true"
    )
    choices: dict[str, dict[str, float]] = Field(
        default_factory=dict, description="question id -> {option key: probability}, sum 1"
    )
    scores: dict[str, dict[str, float]] = Field(
        default_factory=dict, description="question id -> {level index: probability}, sum 1"
    )


class LlmBackend:
    """Asks the `vx-extract` combo (or another) to answer the question set in one call."""

    name: BackendName = "llm"
    revision: str | None = None
    context_tokens: int | None = None  # the LLM client truncates long text itself

    def __init__(self, llm: LlmClient, combo: str) -> None:
        self._llm = llm
        self.model: str | None = combo

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    async def answer(
        self, states: Sequence[str], questions: Sequence[Question]
    ) -> list[dict[str, Answer]]:
        task = describe_questions(questions)
        results: list[dict[str, Answer]] = []
        for state in states:
            outcome = await self._llm.structured(task, state, LlmDecisionOut, combo=self.model)
            if outcome.value is None:
                raise DecisionBackendError(f"LLM gave no usable answer ({outcome.meta.outcome})")
            results.append(to_answers(outcome.value, questions))
        return results


def describe_questions(questions: Sequence[Question]) -> str:
    """The task text listing every question with its id, options or levels."""
    lines = [TASK_HEADER, "", "nouls (probability that the statement is true):"]
    lines += [f"- {q.id}: {q.instructions}" for q in questions if isinstance(q, Noul)]
    lines += ["", "choices (probability for each option key, summing to 1):"]
    for q in questions:
        if isinstance(q, Choice):
            options = "; ".join(f"{key} = {text}" for key, text in q.options.items())
            lines.append(f"- {q.id}: {q.instructions} Options: {options}")
    lines += ["", "scores (probability for each level index, summing to 1):"]
    for q in questions:
        if isinstance(q, Score):
            levels = "; ".join(f"{i} = {text}" for i, text in enumerate(q.levels))
            lines.append(f"- {q.id}: {q.instructions} Levels: {levels}")
    return "\n".join(lines)


def to_answers(out: LlmDecisionOut, questions: Sequence[Question]) -> dict[str, Answer]:
    """Map the LLM's JSON onto typed answers.

    Raises:
        DecisionBackendError: a question is missing or has no usable probabilities.
    """
    answers: dict[str, Answer] = {}
    for q in questions:
        if isinstance(q, Noul) and q.id in out.nouls:
            answers[q.id] = noul_answer(q.id, out.nouls[q.id], self_reported=True)
        elif isinstance(q, Choice) and q.id in out.choices:
            given = out.choices[q.id]
            weights = {option: given.get(option, 0.0) for option in q.options}
            answers[q.id] = choice_answer(q.id, weights, self_reported=True)
        elif isinstance(q, Score) and q.id in out.scores:
            levels = out.scores[q.id]
            per_level = [levels.get(str(level), 0.0) for level in range(len(q.levels))]
            answers[q.id] = score_answer(q.id, per_level, self_reported=True)
        else:
            raise DecisionBackendError(f"LLM answer is missing question {q.id!r}")
    return answers
