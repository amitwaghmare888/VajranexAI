"""Cheap reachability check of the LLM gateway for `/health/ready`.

Lists models (`GET /models`) with a short timeout and remembers the answer for a minute, so
readiness polling never spends quota and never waits on a slow provider. It never raises.
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import httpx2

from app.infra.llm import LlmConfig

ProbeStatus = Literal["ok", "disabled", "unavailable"]

PROBE_TIMEOUT_SECONDS = 5.0  # a cold OmniRoute lists models in about 2.5 s
PROBE_CACHE_SECONDS = 60.0


@dataclass(frozen=True, slots=True)
class ProbeResult:
    status: ProbeStatus
    detail: str | None = None


class LlmGatewayProbe:
    """Reports `ok`, `disabled` (offline mode) or `unavailable` for the OmniRoute gateway.

    Args:
        config: Gateway settings.
        transport: HTTP transport override for tests.
        monotonic: Clock for the result cache (tests pass a fake).
    """

    def __init__(
        self,
        config: LlmConfig,
        transport: httpx2.AsyncBaseTransport | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config
        self._transport = transport
        self._monotonic = monotonic
        self._cached: tuple[float, ProbeResult] | None = None
        self._lock = asyncio.Lock()

    async def check(self) -> ProbeResult:
        """Return the gateway status, probing at most once per `PROBE_CACHE_SECONDS`."""
        if not self._config.enabled:
            return ProbeResult("disabled", "Off: LLM_ENABLED is false (offline mode)")
        async with self._lock:
            now = self._monotonic()
            if self._cached is not None and now - self._cached[0] < PROBE_CACHE_SECONDS:
                return self._cached[1]
            result = await self._probe()
            self._cached = (self._monotonic(), result)
            return result

    async def _probe(self) -> ProbeResult:
        headers = {}
        key = self._config.api_key.get_secret_value()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        try:
            async with httpx2.AsyncClient(
                base_url=self._config.base_url,
                headers=headers,
                timeout=PROBE_TIMEOUT_SECONDS,
                transport=self._transport,
                trust_env=False,
            ) as client:
                response = await client.get("/models")
        except httpx2.TimeoutException:
            return ProbeResult("unavailable", "Gateway timed out")
        except httpx2.HTTPError as exc:
            return ProbeResult("unavailable", f"Gateway unreachable ({type(exc).__name__})")
        if response.status_code in (401, 403):
            return ProbeResult("unavailable", "Gateway rejected the API key")
        if response.status_code != 200:
            return ProbeResult("unavailable", f"Gateway answered HTTP {response.status_code}")
        return ProbeResult("ok", "Gateway reachable")
