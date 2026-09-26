"""LLM decision backend over a fake gateway: self-reported probabilities, strict completeness."""

import json
from typing import Any

import httpx2
import pytest
from pydantic import SecretStr

from app.decide.backends.llm_backend import LlmBackend, LlmDecisionOut, describe_questions
from app.decide.base import DecisionBackendError
from app.decide.questions import INTENSITY_ID, NOUL_IDS, QUESTION_SET, STAGE
from app.infra.llm import LlmClient, LlmConfig


def _client(reply: dict[str, Any]) -> LlmClient:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        content = json.dumps(reply)
        return httpx2.Response(200, json={"choices": [{"message": {"content": content}}]})

    config = LlmConfig(
        enabled=True,
        base_url="http://omniroute.test/v1",
        api_key=SecretStr("sk-fake"),
        extract_combo="vx-extract",
        narrate_combo="vx-narrate",
        timeout_seconds=5,
        max_concurrency=1,
    )
    return LlmClient(config, transport=httpx2.MockTransport(handler))


def _full_reply() -> dict[str, Any]:
    return LlmDecisionOut(
        nouls=dict.fromkeys(NOUL_IDS, 0.2) | {"urgency": 0.9},
        choices={"stage": {"S2_SOCIAL_ENGINEERING": 0.7, "benign": 0.3}},
        scores={INTENSITY_ID: {"0": 0.1, "1": 0.2, "2": 0.6, "3": 0.1}},
    ).model_dump()


async def test_maps_the_reply_to_self_reported_answers() -> None:
    backend = LlmBackend(_client(_full_reply()), "vx-extract")

    [answers] = await backend.answer(["Turant karo"], QUESTION_SET)

    assert answers["urgency"].probability == 0.9
    assert answers["urgency"].self_reported is True
    assert answers["stage"].value == "S2_SOCIAL_ENGINEERING"
    assert set(answers["stage"].probabilities) == set(STAGE.options)
    assert answers[INTENSITY_ID].value == pytest.approx(1.7)


async def test_missing_question_is_an_error() -> None:
    reply = _full_reply()
    del reply["nouls"]["urgency"]

    with pytest.raises(DecisionBackendError, match="urgency"):
        await LlmBackend(_client(reply), "vx-extract").answer(["x"], QUESTION_SET)


def test_task_lists_every_question_id() -> None:
    task = describe_questions(QUESTION_SET)

    for question in QUESTION_SET:
        assert f"- {question.id}:" in task
    assert "S8_MONEY_MOVEMENT = moves money" in task
