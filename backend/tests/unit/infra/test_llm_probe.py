"""Gateway probe: cheap GET /models, cached, never a chat completion."""

import httpx2
from pydantic import SecretStr

from app.infra.llm import LlmConfig
from app.infra.llm_probe import PROBE_CACHE_SECONDS, LlmGatewayProbe


def _config(enabled: bool = True) -> LlmConfig:
    return LlmConfig(
        enabled=enabled,
        base_url="http://omniroute.test/v1",
        api_key=SecretStr("sk-fake"),
        extract_combo="vx-extract",
        narrate_combo="vx-narrate",
        timeout_seconds=5,
        max_concurrency=3,
    )


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _probe(handler: httpx2.MockTransport, clock: _Clock | None = None) -> LlmGatewayProbe:
    return LlmGatewayProbe(_config(), transport=handler, monotonic=clock or _Clock())


async def test_disabled_gateway_is_not_contacted() -> None:
    calls: list[str] = []
    transport = httpx2.MockTransport(lambda r: calls.append(r.url.path) or httpx2.Response(200))
    probe = LlmGatewayProbe(_config(enabled=False), transport=transport)

    result = await probe.check()

    assert result.status == "disabled"
    assert calls == []


async def test_lists_models_and_caches_the_result_for_a_minute() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append((request.method, request.url.path))
        return httpx2.Response(200, json={"data": [{"id": "vx-extract"}]})

    clock = _Clock()
    probe = _probe(httpx2.MockTransport(handler), clock)

    assert (await probe.check()).status == "ok"
    clock.now += PROBE_CACHE_SECONDS - 1
    assert (await probe.check()).status == "ok"
    assert calls == [("GET", "/v1/models")]

    clock.now += 2
    await probe.check()
    assert len(calls) == 2


async def test_rejected_key_and_errors_report_unavailable() -> None:
    unauthorized = _probe(httpx2.MockTransport(lambda _r: httpx2.Response(401)))
    assert (await unauthorized.check()).detail == "gateway rejected the API key"

    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    down = await _probe(httpx2.MockTransport(refuse)).check()
    assert down.status == "unavailable"
    assert down.detail == "gateway unreachable (ConnectError)"

    failing = await _probe(httpx2.MockTransport(lambda _r: httpx2.Response(500))).check()
    assert (failing.status, failing.detail) == ("unavailable", "gateway answered HTTP 500")
