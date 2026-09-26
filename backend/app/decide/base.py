"""The interface every decision backend implements (rules, Laya, LLM; Jev later if keyed)."""

from collections.abc import Sequence
from typing import Protocol

from app.decide.types import Answer, BackendName, Question


class DecisionBackendError(Exception):
    """A backend could not answer (model missing, gateway down, malformed output).

    `DecisionService` catches it and answers with the rules backend instead.
    """


class DecisionBackend(Protocol):
    """Answers typed questions about PII-masked text.

    Attributes:
        name: Backend id recorded on every result.
        model: Checkpoint or combo that answers, if any.
        revision: Pinned model revision, if any.
        context_tokens: Largest state (in `count_tokens` units) one call can read; None means
            no limit, so the service never splits the text.
    """

    name: BackendName
    model: str | None
    revision: str | None
    context_tokens: int | None

    def count_tokens(self, text: str) -> int:
        """Length of `text` in the backend's own units (tokens for models)."""
        ...

    async def answer(
        self, states: Sequence[str], questions: Sequence[Question]
    ) -> list[dict[str, Answer]]:
        """Answer every question for each state (one chunk of evidence each).

        Returns:
            One `{question_id: Answer}` map per state, in input order, covering every question.

        Raises:
            DecisionBackendError: the backend is unavailable or produced unusable output.
        """
        ...
