"""Laya backend with a fake model object: request shape, answer mapping, errors. No downloads."""

from typing import Any

import pytest

from app.decide.backends import laya_backend
from app.decide.backends.laya_backend import (
    LayaBackend,
    LayaUnavailable,
    load_laya_backend,
    to_laya_questions,
)
from app.decide.base import DecisionBackendError
from app.decide.questions import INTENSITY_ID, NOUL_IDS, QUESTION_SET, STAGE


class FakeAgent:
    """Mimics `laya.Agent.predict_batch` output for the VAJRANEX question set."""

    def __init__(self, broken: bool = False) -> None:
        self.cfg: dict[str, Any] = {"max_len": 1024, "head_max_len": 256}
        self.broken = broken
        self.calls: list[tuple[list[str], dict[str, dict[str, Any]]]] = []

    def predict_batch(
        self, states: list[str], questions: dict[str, dict[str, Any]]
    ) -> list[dict[str, Any]]:
        self.calls.append((states, questions))
        if self.broken:
            raise RuntimeError("CUDA out of memory")
        return [self._result(state) for state in states]

    @staticmethod
    def _result(state: str) -> dict[str, Any]:
        otp = 0.93 if "OTP" in state else 0.04
        stage_probs = dict.fromkeys(STAGE.options, 0.02)
        stage_probs["S4_CREDENTIAL_HARVEST"] = 0.82
        answers: dict[str, Any] = {qid: {"type": "noul", "noul": 0.1} for qid in NOUL_IDS}
        answers["requests_otp_or_password"] = {"type": "noul", "noul": otp}
        answers["stage"] = {
            "type": "choice",
            "choice": "S4_CREDENTIAL_HARVEST",
            "probabilities": stage_probs,
        }
        answers[INTENSITY_ID] = {
            "type": "score",
            "score": 1.9,
            "probabilities": {"0": 0.1, "1": 0.2, "2": 0.4, "3": 0.3},
        }
        return {"model": "laya-rl-agent", "answers": answers, "usage": {"input_tokens": 40}}


def _backend(agent: FakeAgent) -> LayaBackend:
    return LayaBackend(
        agent,
        model="convaiinnovations/laya-multilingual",
        revision="e4e9ddf",
        count_tokens=lambda text: len(text.split()),
    )


def test_questions_are_sent_in_laya_format() -> None:
    request = to_laya_questions(QUESTION_SET)

    assert request["stage"] == {
        "type": "choice",
        "instructions": STAGE.instructions,
        "criteria": STAGE.options,
    }
    assert request["urgency"]["type"] == "noul"
    assert "criteria" not in request["urgency"]
    assert request[INTENSITY_ID]["type"] == "score"
    assert len(request[INTENSITY_ID]["criteria"]) == 4


async def test_answers_every_chunk_in_one_batched_call() -> None:
    agent = FakeAgent()

    results = await _backend(agent).answer(["Share the OTP now", "hello"], QUESTION_SET)

    assert len(agent.calls) == 1
    assert agent.calls[0][0] == ["Share the OTP now", "hello"]
    first, second = results
    assert first["requests_otp_or_password"].probability == pytest.approx(0.93)
    assert second["requests_otp_or_password"].probability == pytest.approx(0.04)
    assert first["stage"].value == "S4_CREDENTIAL_HARVEST"
    assert first[INTENSITY_ID].value == pytest.approx(1.9)
    assert first["urgency"].self_reported is False


def test_context_budget_leaves_room_for_the_question_head() -> None:
    backend = _backend(FakeAgent())

    assert backend.context_tokens == 1024 - 256 - 16
    assert backend.count_tokens("one two three") == 3


async def test_inference_errors_become_backend_errors() -> None:
    with pytest.raises(DecisionBackendError, match="RuntimeError"):
        await _backend(FakeAgent(broken=True)).answer(["x"], QUESTION_SET)


async def test_malformed_answers_become_backend_errors() -> None:
    class Missing(FakeAgent):
        @staticmethod
        def _result(state: str) -> dict[str, Any]:
            return {"answers": {}}

    with pytest.raises(DecisionBackendError, match="malformed"):
        await _backend(Missing()).answer(["x"], QUESTION_SET)


def test_loader_reports_missing_ml_dependencies(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_module(name: str) -> None:
        raise ImportError(name)

    monkeypatch.setattr(laya_backend.importlib, "import_module", no_module)

    with pytest.raises(LayaUnavailable, match="not installed"):
        load_laya_backend("convaiinnovations/laya-multilingual", "rev", "cpu")


def test_loader_pins_the_revision_and_loads_the_local_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    class Hub:
        @staticmethod
        def snapshot_download(repo: str, *, revision: str, allow_patterns: list[str]) -> str:
            seen.update(repo=repo, revision=revision, patterns=allow_patterns)
            return "C:/hf-cache/snapshot"

    class Tokenizer:
        def __call__(self, text: str, add_special_tokens: bool) -> dict[str, list[int]]:
            return {"input_ids": [0] * len(text.split())}

    class Laya:
        class Agent(FakeAgent):
            def __init__(self, path: str, device: str) -> None:
                super().__init__()
                seen.update(path=path, device=device)
                self.tok = Tokenizer()

    modules = {"laya": Laya, "huggingface_hub": Hub}
    monkeypatch.setattr(laya_backend.importlib, "import_module", modules.__getitem__)

    backend = load_laya_backend("convaiinnovations/laya-multilingual", "e4e9ddf", "cpu")

    assert seen["revision"] == "e4e9ddf"
    assert seen["path"] == "C:/hf-cache/snapshot"
    assert seen["device"] == "cpu"
    assert "model.safetensors" in seen["patterns"]
    assert backend.count_tokens("a b c d") == 4
    assert (backend.model, backend.revision) == ("convaiinnovations/laya-multilingual", "e4e9ddf")
