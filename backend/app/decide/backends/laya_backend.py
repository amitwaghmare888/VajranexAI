"""Laya decision backend: the open-source Laya encoder (Apache 2.0) running on this machine.

Uses the `laya` package API as of 0.3.20 (read from its source): `laya.Agent(path, device=...)`
loads a checkpoint directory and `Agent.predict_batch(states, questions)` answers the same
questions for several states in shared forward passes. Answers come back as
`{"answers": {qid: {"choice"/"score"/"noul": ..., "probabilities": {...}}}}`.

`laya.Agent` has no revision argument, so the pinned revision is downloaded with
`huggingface_hub.snapshot_download(revision=...)` and the local directory is passed to it.
`laya` and `huggingface_hub` are optional (uv dependency group "ml") and imported lazily.
"""

import importlib
import threading
from collections.abc import Callable, Sequence
from typing import Any, Protocol

import anyio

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

# Files a Laya checkpoint needs (the same list `laya.Agent` downloads itself).
CHECKPOINT_FILES = ["rl_agent_config.json", "model.safetensors", "tokenizer/*", "encoder/*"]
# Tokens reserved beyond the question head for special and marker tokens.
_SEQUENCE_MARGIN = 16


class LayaUnavailable(DecisionBackendError):  # noqa: N818 - reads as a state, like the others
    """The `ml` dependencies are not installed or the checkpoint could not be loaded."""


class LayaAgent(Protocol):
    """The part of `laya.Agent` this backend uses (tests pass a fake)."""

    cfg: dict[str, Any]

    def predict_batch(
        self, states: list[str], questions: dict[str, dict[str, Any]]
    ) -> list[dict[str, Any]]: ...


class LayaBackend:
    """Runs a loaded Laya agent in a worker thread so the event loop never blocks.

    Args:
        agent: A loaded `laya.Agent` (or a fake with the same `predict_batch`).
        model: Checkpoint id, e.g. "convaiinnovations/laya-multilingual".
        revision: Pinned Hugging Face commit.
        count_tokens: Token counter of the checkpoint's tokenizer.
    """

    name: BackendName = "laya"

    def __init__(
        self,
        agent: LayaAgent,
        *,
        model: str,
        revision: str | None,
        count_tokens: Callable[[str], int],
    ) -> None:
        self._agent = agent
        self._count = count_tokens
        self._lock = threading.Lock()  # one forward pass at a time on the CPU
        self.model: str | None = model
        self.revision: str | None = revision
        max_len = int(agent.cfg.get("max_len", 512))
        head_max_len = int(agent.cfg.get("head_max_len", 192))
        # The state shares the sequence with the question head; this is what is left for it.
        self.context_tokens: int | None = max_len - head_max_len - _SEQUENCE_MARGIN

    def count_tokens(self, text: str) -> int:
        return self._count(text)

    async def answer(
        self, states: Sequence[str], questions: Sequence[Question]
    ) -> list[dict[str, Answer]]:
        request = to_laya_questions(questions)
        try:
            raw = await anyio.to_thread.run_sync(self._predict, list(states), request)
        except Exception as exc:
            raise DecisionBackendError(f"Laya inference failed ({type(exc).__name__})") from exc
        if len(raw) != len(states):
            raise DecisionBackendError("Laya returned a different number of results")
        return [from_laya_answers(result, questions) for result in raw]

    def _predict(
        self, states: list[str], questions: dict[str, dict[str, Any]]
    ) -> list[dict[str, Any]]:
        with self._lock:
            return self._agent.predict_batch(states, questions)


def to_laya_questions(questions: Sequence[Question]) -> dict[str, dict[str, Any]]:
    """Our question models as Laya's `{qid: {"type", "instructions", "criteria"}}` mapping."""
    request: dict[str, dict[str, Any]] = {}
    for q in questions:
        entry: dict[str, Any] = {"type": q.kind, "instructions": q.instructions}
        if isinstance(q, Choice):
            entry["criteria"] = q.options
        elif isinstance(q, Score):
            entry["criteria"] = q.levels
        request[q.id] = entry
    return request


def from_laya_answers(result: dict[str, Any], questions: Sequence[Question]) -> dict[str, Answer]:
    """Map one Laya result onto typed answers.

    Raises:
        DecisionBackendError: an answer is missing or malformed.
    """
    raw = result.get("answers", {})
    answers: dict[str, Answer] = {}
    try:
        for q in questions:
            item = raw[q.id]
            if isinstance(q, Noul):
                answers[q.id] = noul_answer(q.id, float(item["noul"]))
            elif isinstance(q, Choice):
                probs = item["probabilities"]
                answers[q.id] = choice_answer(q.id, {o: float(probs[o]) for o in q.options})
            else:
                probs = item["probabilities"]
                levels = [float(probs[str(i)]) for i in range(len(q.levels))]
                answers[q.id] = score_answer(q.id, levels)
    except (KeyError, TypeError, ValueError) as exc:
        raise DecisionBackendError(f"Laya answer is malformed ({type(exc).__name__})") from exc
    return answers


def load_laya_backend(checkpoint: str, revision: str, device: str) -> LayaBackend:
    """Download (once) the pinned checkpoint and load it. Blocking: call from a worker thread.

    Raises:
        LayaUnavailable: the `ml` group is not installed, or download or load failed.
    """
    try:
        laya = importlib.import_module("laya")
        hub = importlib.import_module("huggingface_hub")
    except ImportError as exc:
        raise LayaUnavailable(
            "the laya package is not installed (uv --directory backend sync --group ml)"
        ) from exc
    try:
        local_dir = hub.snapshot_download(
            checkpoint, revision=revision, allow_patterns=CHECKPOINT_FILES
        )
        agent = laya.Agent(local_dir, device=device)
    except Exception as exc:
        raise LayaUnavailable(f"could not load {checkpoint} ({type(exc).__name__})") from exc

    def count_tokens(text: str) -> int:
        return len(agent.tok(text, add_special_tokens=False)["input_ids"])

    return LayaBackend(agent, model=checkpoint, revision=revision, count_tokens=count_tokens)
