"""DecisionService: masking, entity types, chunking, caching and fallback to rules."""

from collections.abc import Sequence
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.decide import service as service_module
from app.decide.backends.laya_backend import LayaUnavailable
from app.decide.backends.rules_backend import RulesBackend
from app.decide.questions import QUESTION_SET
from app.decide.service import DecisionService, build_state, create_decision_service
from app.decide.types import Answer, BackendName, Question
from app.infra.cache import ResponseCache
from app.infra.llm import LlmClient, LlmConfig

SCAM = "Turant OTP bhejo 9876543210 par, warna account block ho jayega"


class FakeBackend:
    """Records the states it sees; answers like the rules backend or raises."""

    name: BackendName = "laya"
    model: str | None = "fake-model"
    revision: str | None = "rev-1"

    def __init__(self, *, fail: bool = False, context_tokens: int | None = None) -> None:
        self.fail = fail
        self.context_tokens = context_tokens
        self.calls: list[list[str]] = []

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    async def answer(
        self, states: Sequence[str], questions: Sequence[Question]
    ) -> list[dict[str, Answer]]:
        self.calls.append(list(states))
        if self.fail:
            raise RuntimeError("model crashed")
        rules = RulesBackend()
        return [rules.answer_one(state, questions) for state in states]


def _service(backend: FakeBackend, cache: ResponseCache | None = None) -> DecisionService:
    return DecisionService(backend, fallback=RulesBackend(), cache=cache)


async def test_backend_sees_masked_text_and_entity_types_only() -> None:
    backend = FakeBackend()

    result = await _service(backend).decide(SCAM, entity_types=["Phone", "Phone", "<script>"])

    [[state]] = backend.calls
    assert "9876543210" not in state
    assert "<PHONE_1>" in state
    assert state.endswith("Identifier types present: Phone")
    assert result.backend == "laya"
    assert result.fallback_from is None
    assert set(result.answers) == {q.id for q in QUESTION_SET}


async def test_falls_back_to_rules_when_the_backend_raises() -> None:
    result = await _service(FakeBackend(fail=True)).decide(SCAM)

    assert result.backend == "rules"
    assert result.fallback_from == "laya"
    assert result.answers["requests_otp_or_password"].probability > 0.5


async def test_offline_the_llm_backend_is_not_asked_but_a_local_one_is() -> None:
    llm, laya = FakeBackend(), FakeBackend()
    llm.name = "llm"

    offline_llm = await _service(llm).decide(SCAM, allow_external=False)
    offline_laya = await _service(laya).decide(SCAM, allow_external=False)

    assert (offline_llm.backend, offline_llm.fallback_from, llm.calls) == ("rules", "llm", [])
    assert (offline_laya.backend, len(laya.calls)) == ("laya", 1)  # runs locally


async def test_falls_back_when_the_backend_skips_a_question() -> None:
    class Incomplete(FakeBackend):
        async def answer(
            self, states: Sequence[str], questions: Sequence[Question]
        ) -> list[dict[str, Answer]]:
            full = await super().answer(states, questions)
            return [{k: v for k, v in answers.items() if k != "urgency"} for answers in full]

    result = await _service(Incomplete()).decide(SCAM)

    assert result.fallback_from == "laya"


async def test_long_text_is_chunked_to_the_backend_context() -> None:
    backend = FakeBackend(context_tokens=40)
    text = "\n".join(f"Line {i} of an ordinary conversation about lunch plans." for i in range(30))

    result = await _service(backend).decide(text + "\nTurant OTP bhejo.")

    [states] = backend.calls
    assert result.chunks == len(states) > 1
    assert all(backend.count_tokens(state) <= 40 for state in states)
    assert result.answers["requests_otp_or_password"].probability > 0.5  # max over chunks


async def test_repeat_decision_is_served_from_the_cache(response_cache: ResponseCache) -> None:
    backend = FakeBackend()
    service = _service(backend, cache=response_cache)

    first = await service.decide(SCAM)
    second = await service.decide(SCAM)

    assert len(backend.calls) == 1
    assert second.cache_hit is True
    assert second.answers == first.answers


def test_build_state_without_entities_is_the_masked_text() -> None:
    assert build_state("  call 9876543210  ") == "call <PHONE_1>"


def _settings(tmp_path: Path, **overrides: object) -> Settings:
    return Settings(_env_file=None, secret_key_file=tmp_path / ".s", **overrides)


def _llm() -> LlmClient:
    return LlmClient(
        LlmConfig(
            enabled=False,
            base_url="http://omniroute.test/v1",
            api_key=SecretStr(""),
            extract_combo="vx-extract",
            narrate_combo="vx-narrate",
            timeout_seconds=5,
            max_concurrency=1,
        )
    )


async def test_factory_builds_rules_by_default(tmp_path: Path) -> None:
    service = await create_decision_service(_settings(tmp_path), _llm(), None)

    assert service.status.configured == service.status.active == "rules"


async def test_factory_llm_backend_falls_back_while_offline(tmp_path: Path) -> None:
    service = await create_decision_service(_settings(tmp_path, decide_backend="llm"), _llm(), None)

    result = await service.decide(SCAM)

    assert service.status.active == "llm"
    assert result.backend == "rules"
    assert result.fallback_from == "llm"


async def test_factory_reports_laya_unavailable_and_runs_on_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(*_args: object) -> None:
        raise LayaUnavailable("the laya package is not installed")

    monkeypatch.setattr(service_module, "load_laya_backend", unavailable)

    service = await create_decision_service(
        _settings(tmp_path, decide_backend="laya"), _llm(), None
    )

    assert service.status.configured == "laya"
    assert service.status.active == "rules"
    assert service.status.detail == "the laya package is not installed"
    assert (await service.decide(SCAM)).backend == "rules"
