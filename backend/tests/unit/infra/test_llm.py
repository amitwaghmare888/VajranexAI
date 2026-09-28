"""LLM client against a fake OmniRoute transport: no network, no real keys."""

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from pydantic import BaseModel, SecretStr

from app.infra.cache import ResponseCache
from app.infra.llm import LlmClient, LlmConfig

PHONE = "+91 98765 43210"
EMAIL = "fake.agent@example.com"
SCAM = f"Aapka KYC pending hai. Turant {PHONE} par call karo ya {EMAIL} par likho."


class Contact(BaseModel):
    summary: str
    callback: str | None = None


Handler = Callable[[httpx2.Request], Any]


def _config(**overrides: Any) -> LlmConfig:
    values: dict[str, Any] = {
        "enabled": True,
        "base_url": "http://omniroute.test/v1",
        "api_key": SecretStr("sk-fake"),
        "extract_combo": "vx-extract",
        "narrate_combo": "vx-narrate",
        "timeout_seconds": 5.0,
        "max_concurrency": 3,
    }
    values.update(overrides)
    return LlmConfig(**values)


def _completion(content: str, model: str = "groq/llama-3.3-70b") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "model": model,
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30},
        },
    )


class Recorder:
    """Fake transport that answers from a script and records every request body."""

    def __init__(self, *replies: Handler) -> None:
        self.replies = list(replies)
        self.bodies: list[dict[str, Any]] = []
        self.headers: list[httpx2.Headers] = []

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.bodies.append(json.loads(request.content))
        self.headers.append(request.headers)
        reply = self.replies.pop(0)
        result = reply(request)
        if asyncio.iscoroutine(result):
            result = await result
        assert isinstance(result, httpx2.Response)
        return result

    def client(self, cache: ResponseCache | None = None, **config: Any) -> LlmClient:
        return LlmClient(_config(**config), cache=cache, transport=httpx2.MockTransport(self))


def _reply(content: str) -> Handler:
    return lambda _request: _completion(content)


async def test_success_returns_validated_model_and_metadata() -> None:
    recorder = Recorder(_reply('{"summary": "KYC scam", "callback": null}'))
    client = recorder.client()

    result = await client.structured("Summarise the message.", SCAM, Contact)

    assert result.value == Contact(summary="KYC scam")
    assert result.meta.outcome == "ok"
    assert result.meta.model == "groq/llama-3.3-70b"
    assert result.meta.validated_first_try is True
    assert result.meta.attempts == 1
    assert (result.meta.prompt_tokens, result.meta.completion_tokens) == (120, 30)
    assert result.meta.cache_hit is False
    body = recorder.bodies[0]
    assert body["model"] == "vx-extract"
    assert body["temperature"] == 0
    assert body["response_format"] == {"type": "json_object"}
    assert recorder.headers[0]["authorization"] == "Bearer sk-fake"
    await client.aclose()


async def test_invalid_json_is_retried_once_with_the_error() -> None:
    recorder = Recorder(
        _reply("Sure! Here is the answer: summary is KYC scam"),
        _reply('```json\n{"summary": "KYC scam"}\n```'),
    )
    client = recorder.client()

    result = await client.structured("Summarise.", "hello", Contact)

    assert result.value == Contact(summary="KYC scam")
    assert result.meta.attempts == 2
    assert result.meta.validated_first_try is False
    assert result.meta.prompt_tokens == 240
    retry = recorder.bodies[1]["messages"]
    assert retry[-2]["role"] == "assistant"
    assert "not valid for the schema" in retry[-1]["content"]
    await client.aclose()


async def test_still_invalid_after_retry_returns_none() -> None:
    recorder = Recorder(_reply("not json"), _reply('{"wrong": 1}'))
    client = recorder.client()

    result = await client.structured("Summarise.", "hello", Contact)

    assert result.value is None
    assert result.meta.outcome == "invalid_output"
    assert len(recorder.bodies) == 2
    await client.aclose()


async def test_timeout_returns_none_without_raising() -> None:
    async def slow(_request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(2)
        return _completion('{"summary": "late"}')

    client = Recorder(slow).client(timeout_seconds=0.05)

    result = await client.structured("Summarise.", "hello", Contact)

    assert result.value is None
    assert result.meta.outcome == "timeout"
    await client.aclose()


async def test_one_deadline_covers_every_attempt_and_narration_has_its_own() -> None:
    async def slow_invalid(_request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(0.15)
        return _completion("not json")

    client = Recorder(*[slow_invalid] * 4).client(timeout_seconds=0.2, narrate_timeout_seconds=1.0)

    extract = await client.structured("Summarise.", "hello", Contact)
    narrate = await client.structured("Summarise.", "hello", Contact, combo="vx-narrate")

    # Two 0.15 s attempts exceed the 0.2 s extraction deadline, but fit the narrate one.
    assert extract.meta.outcome == "timeout"
    assert extract.meta.latency_ms < 300
    assert narrate.meta.outcome == "invalid_output"
    await client.aclose()


async def test_gateway_error_returns_none() -> None:
    client = Recorder(lambda _r: httpx2.Response(502, json={"error": "upstream"})).client()

    result = await client.structured("Summarise.", "hello", Contact)

    assert result.value is None
    assert result.meta.outcome == "gateway_error"
    await client.aclose()


async def test_disabled_client_never_touches_the_transport() -> None:
    recorder = Recorder()
    client = recorder.client(enabled=False)

    result = await client.structured("Summarise.", SCAM, Contact)

    assert result.value is None
    assert result.meta.outcome == "disabled"
    assert recorder.bodies == []
    await client.aclose()


async def test_repeat_call_is_served_from_the_cache(response_cache: ResponseCache) -> None:
    recorder = Recorder(_reply('{"summary": "KYC scam", "callback": "<PHONE_1>"}'))
    client = recorder.client(cache=response_cache)

    first = await client.structured("Extract the callback.", SCAM, Contact)
    second = await client.structured("Extract the callback.", SCAM, Contact)

    assert len(recorder.bodies) == 1
    assert second.meta.cache_hit is True
    assert second.value == first.value
    assert second.value is not None
    assert second.value.callback == PHONE
    await client.aclose()


async def test_cache_stores_masked_values_only(response_cache: ResponseCache) -> None:
    recorder = Recorder(_reply('{"summary": "call <PHONE_1>", "callback": "<PHONE_1>"}'))
    client = recorder.client(cache=response_cache)

    await client.structured("Extract the callback.", SCAM, Contact)

    other = SCAM.replace("98765 43210", "91234 56789")
    result = await client.structured("Extract the callback.", other, Contact)
    assert result.meta.cache_hit is True  # same masked text, same key
    assert result.value is not None
    assert result.value.callback == "+91 91234 56789"
    await client.aclose()


async def test_pii_never_reaches_the_transport_and_is_restored() -> None:
    recorder = Recorder(_reply('{"summary": "Asks to call <PHONE_1>", "callback": "<PHONE_1>"}'))
    client = recorder.client()

    result = await client.structured("Extract the callback.", SCAM, Contact)

    sent = json.dumps(recorder.bodies[0], ensure_ascii=False)
    for secret in (PHONE, "9876543210", "98765", EMAIL):
        assert secret not in sent
    assert "<PHONE_1>" in sent
    assert "<EMAIL_1>" in sent
    assert result.value == Contact(summary=f"Asks to call {PHONE}", callback=PHONE)
    await client.aclose()


async def test_json_mode_rejection_falls_back_to_prompt_only_json() -> None:
    rejected = httpx2.Response(400, json={"error": "response_format is not supported"})
    recorder = Recorder(
        lambda _r: rejected, _reply('{"summary": "ok"}'), _reply('{"summary": "x"}')
    )
    client = recorder.client()

    first = await client.structured("Summarise.", "hello", Contact)
    await client.structured("Summarise again.", "hello", Contact)

    assert first.value == Contact(summary="ok")
    assert "response_format" in recorder.bodies[0]
    assert "response_format" not in recorder.bodies[1]
    assert "response_format" not in recorder.bodies[2]  # remembered for this combo
    await client.aclose()


async def test_narrate_combo_is_used_when_requested() -> None:
    recorder = Recorder(_reply('{"summary": "two sentences"}'))
    client = recorder.client()

    result = await client.structured("Write a summary.", "facts", Contact, combo="vx-narrate")

    assert recorder.bodies[0]["model"] == "vx-narrate"
    assert result.meta.combo == "vx-narrate"
    await client.aclose()


@pytest.mark.parametrize("limit", [1, 3])
async def test_concurrency_is_capped(limit: int) -> None:
    active = 0
    peak = 0

    async def tracked(_request: httpx2.Request) -> httpx2.Response:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.02)
        active -= 1
        return _completion('{"summary": "ok"}')

    client = Recorder(*[tracked] * 6).client(max_concurrency=limit)

    await asyncio.gather(*(client.structured(f"task {i}", "hello", Contact) for i in range(6)))

    assert peak == limit
    await client.aclose()


async def test_workspace_offline_mode_makes_no_call() -> None:
    recorder = Recorder()
    client = recorder.client()

    result = await client.structured("Summarise the message.", SCAM, Contact, allow_external=False)

    assert (result.value, result.meta.outcome) == (None, "disabled")
    assert recorder.bodies == []
    await client.aclose()
