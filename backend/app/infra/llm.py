"""Structured LLM calls through the self-hosted OmniRoute gateway (OpenAI-compatible API).

Every call is PII-masked, truncated, cached, rate-limited and time-boxed, and it never raises:
when the gateway is disabled, unreachable or returns unusable output, the result's `value` is
None and the caller uses its rule-based fallback (see the free-tier-llm skill).
"""

import asyncio
import time
from dataclasses import dataclass, replace
from typing import Any, Generic, Literal, TypeVar

import httpx2
import structlog
from pydantic import BaseModel, SecretStr, ValidationError

from app.core.config import Settings
from app.infra.cache import ResponseCache, cache_key
from app.infra.llm_prompt import (
    PROMPT_VERSION,
    build_messages,
    retry_messages,
    schema_json,
    strip_fences,
    truncate_for_prompt,
)
from app.tools.pii_mask import mask, unmask_json

logger = structlog.get_logger(__name__)

T = TypeVar("T", bound=BaseModel)
Outcome = Literal["ok", "cache_hit", "disabled", "invalid_output", "timeout", "gateway_error"]

CACHE_NAMESPACE = "llm"
MAX_ATTEMPTS = 2  # the first answer plus one retry after a validation failure
_ERROR_HINT_CHARS = 300  # validation error text echoed back to the model on retry


@dataclass(frozen=True, slots=True)
class LlmConfig:
    """Gateway settings the client needs (a subset of `Settings`)."""

    enabled: bool
    base_url: str
    api_key: SecretStr
    extract_combo: str
    narrate_combo: str
    # Whole-call deadline (every attempt included) of extraction and any other combo.
    timeout_seconds: float
    max_concurrency: int
    # Whole-call deadline of the narrate combo; None means `timeout_seconds`.
    narrate_timeout_seconds: float | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> "LlmConfig":
        return cls(
            enabled=settings.llm_enabled,
            base_url=settings.llm_base_url.rstrip("/"),
            api_key=settings.llm_api_key,
            extract_combo=settings.llm_extract_combo,
            narrate_combo=settings.llm_narrate_combo,
            timeout_seconds=settings.llm_extract_timeout,
            max_concurrency=settings.llm_max_concurrency,
            narrate_timeout_seconds=settings.llm_narrate_timeout,
        )

    def timeout_for(self, combo: str) -> float:
        if combo == self.narrate_combo and self.narrate_timeout_seconds is not None:
            return self.narrate_timeout_seconds
        return self.timeout_seconds


@dataclass(frozen=True, slots=True)
class LlmCallMeta:
    """What happened on one `structured` call, for tool_runs and the Settings health page."""

    combo: str
    outcome: Outcome
    model: str | None = None  # model that answered, when the gateway reports it
    latency_ms: float = 0.0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    attempts: int = 0
    validated_first_try: bool = False
    input_truncated: bool = False

    @property
    def cache_hit(self) -> bool:
        return self.outcome == "cache_hit"


@dataclass(frozen=True, slots=True)
class LlmResult(Generic[T]):
    """A validated model instance (identifiers restored) or None, plus call metadata."""

    value: T | None
    meta: LlmCallMeta


class _InvalidReply(Exception):  # noqa: N818 - internal control flow, never escapes
    def __init__(self, reply: str, error: str) -> None:
        super().__init__(error)
        self.reply = reply
        self.error = error


class LlmClient:
    """Async client for OmniRoute's `/chat/completions`. One instance per process.

    Args:
        config: Gateway settings.
        cache: Response cache; None disables caching (tests, scripts).
        transport: HTTP transport override; tests pass `httpx2.MockTransport`.
    """

    def __init__(
        self,
        config: LlmConfig,
        cache: ResponseCache | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._cache = cache
        self._semaphore = asyncio.Semaphore(config.max_concurrency)
        # Combos whose model rejected `response_format`; they get the prompt-only JSON rule.
        self._no_json_mode: set[str] = set()
        headers = {"Content-Type": "application/json"}
        key = config.api_key.get_secret_value()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        self._http = httpx2.AsyncClient(
            base_url=config.base_url,
            headers=headers,
            timeout=max(config.timeout_seconds, config.timeout_for(config.narrate_combo)),
            transport=transport,
            trust_env=False,  # never route the local gateway through a system proxy
        )

    @property
    def enabled(self) -> bool:
        return self._config.enabled

    @property
    def narrate_combo(self) -> str:
        return self._config.narrate_combo

    @property
    def extract_combo(self) -> str:
        return self._config.extract_combo

    @property
    def extract_timeout_seconds(self) -> float:
        return self._config.timeout_seconds

    async def aclose(self) -> None:
        await self._http.aclose()

    async def structured(
        self,
        task: str,
        text: str,
        schema: type[T],
        combo: str | None = None,
        *,
        allow_external: bool = True,
    ) -> LlmResult[T]:
        """Ask the gateway to answer `task` about `text` as an instance of `schema`.
        `allow_external=False` (workspace offline mode) disables the call like LLM_ENABLED off.

        `text` is masked with `app.tools.pii_mask` before it leaves the process and truncated to
        the skill's limit; identifiers in the answer are restored from the mask mapping.

        The whole call (queueing for a slot, every attempt) has one deadline: the narrate
        timeout for the narrate combo, the extraction timeout otherwise.

        Returns:
            `LlmResult` whose `value` is None when the LLM is disabled, the gateway fails or
            times out, or the reply is still invalid after one retry. Never raises.
        """
        combo = combo or self._config.extract_combo
        if not self._config.enabled or not allow_external:
            return LlmResult(None, LlmCallMeta(combo=combo, outcome="disabled"))
        started = time.perf_counter()
        masked = mask(text)
        prompt_text, truncated = truncate_for_prompt(masked.text)
        key = cache_key(
            CACHE_NAMESPACE, PROMPT_VERSION, combo, task, schema_json(schema), prompt_text
        )
        meta = LlmCallMeta(combo=combo, outcome="ok", input_truncated=truncated)
        try:
            cached = await self._cache_get(key)
            if cached is not None:
                value = _restore(schema.model_validate(cached), schema, masked.mapping)
                meta = replace(meta, outcome="cache_hit")
                return LlmResult(value, self._finish(meta, started))
            messages = build_messages(task, prompt_text, schema)
            async with asyncio.timeout(self._config.timeout_for(combo)), self._semaphore:
                parsed, meta = await self._ask(combo, messages, schema, meta)
            if parsed is None:
                return LlmResult(None, self._finish(meta, started))
            await self._cache_put(key, parsed.model_dump(mode="json"))
            return LlmResult(_restore(parsed, schema, masked.mapping), self._finish(meta, started))
        except (TimeoutError, httpx2.TimeoutException):
            return LlmResult(None, self._finish(replace(meta, outcome="timeout"), started))
        except Exception as exc:  # never raise: the caller falls back to rules
            logger.warning("llm_call_error", combo=combo, error=type(exc).__name__)
            return LlmResult(None, self._finish(replace(meta, outcome="gateway_error"), started))

    async def _ask(
        self,
        combo: str,
        messages: list[dict[str, Any]],
        schema: type[T],
        meta: LlmCallMeta,
    ) -> tuple[T | None, LlmCallMeta]:
        """Up to `MAX_ATTEMPTS` completions; retries only when the reply fails validation."""
        conversation = messages
        for attempt in range(1, MAX_ATTEMPTS + 1):
            body = await self._complete(combo, conversation)
            meta = _with_usage(meta, body, attempt)
            content = _content_of(body)
            try:
                parsed = _parse(content, schema)
            except _InvalidReply as invalid:
                conversation = retry_messages(messages, invalid.reply, invalid.error)
                continue
            return parsed, replace(meta, validated_first_try=attempt == 1)
        return None, replace(meta, outcome="invalid_output")

    async def _complete(self, combo: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
        """POST one chat completion. Falls back to prompt-only JSON if JSON mode is refused."""
        payload: dict[str, Any] = {"model": combo, "temperature": 0, "messages": messages}
        if combo not in self._no_json_mode:
            payload["response_format"] = {"type": "json_object"}
        response = await self._http.post("/chat/completions", json=payload)
        if "response_format" in payload and _rejects_json_mode(response):
            self._no_json_mode.add(combo)
            del payload["response_format"]
            response = await self._http.post("/chat/completions", json=payload)
        response.raise_for_status()
        body: dict[str, Any] = response.json()
        return body

    async def _cache_get(self, key: str) -> dict[str, Any] | None:
        if self._cache is None:
            return None
        return await asyncio.to_thread(self._cache.get, key)

    async def _cache_put(self, key: str, value: dict[str, Any]) -> None:
        if self._cache is not None:
            await asyncio.to_thread(self._cache.put, key, CACHE_NAMESPACE, value)

    def _finish(self, meta: LlmCallMeta, started: float) -> LlmCallMeta:
        meta = replace(meta, latency_ms=round((time.perf_counter() - started) * 1000, 1))
        logger.info(
            "llm_call",
            combo=meta.combo,
            outcome=meta.outcome,
            model=meta.model,
            latency_ms=meta.latency_ms,
            prompt_tokens=meta.prompt_tokens,
            completion_tokens=meta.completion_tokens,
            attempts=meta.attempts,
            input_truncated=meta.input_truncated,
        )
        return meta


def _rejects_json_mode(response: httpx2.Response) -> bool:
    """A 400 that blames JSON mode: the model behind the combo does not support it."""
    if response.status_code != 400:
        return False
    text = response.text.lower()
    return "response_format" in text or "json" in text


def _content_of(body: dict[str, Any]) -> str:
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return ""
    return content if isinstance(content, str) else ""


def _parse(content: str, schema: type[T]) -> T:
    cleaned = strip_fences(content)
    try:
        return schema.model_validate_json(cleaned)
    except ValidationError as exc:
        raise _InvalidReply(cleaned, _short_error(exc)) from exc


def _short_error(exc: ValidationError) -> str:
    first = exc.errors()[0] if exc.errors() else {"msg": "invalid"}
    where = ".".join(str(part) for part in first.get("loc", ())) or "reply"
    return f"{where}: {first.get('msg', 'invalid')}"[:_ERROR_HINT_CHARS]


def _with_usage(meta: LlmCallMeta, body: dict[str, Any], attempt: int) -> LlmCallMeta:
    """Accumulate token usage across attempts and remember which model answered."""
    raw_usage = body.get("usage")
    usage: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
    model = body.get("model")

    def add(current: int | None, extra: Any) -> int | None:
        return (current or 0) + extra if isinstance(extra, int) else current

    return replace(
        meta,
        attempts=attempt,
        model=model if isinstance(model, str) else meta.model,
        prompt_tokens=add(meta.prompt_tokens, usage.get("prompt_tokens")),
        completion_tokens=add(meta.completion_tokens, usage.get("completion_tokens")),
    )


def _restore(value: T, schema: type[T], mapping: dict[str, str]) -> T:
    """Put the original identifiers back into every string of a validated answer."""
    if not mapping:
        return value
    return schema.model_validate(unmask_json(value.model_dump(mode="json"), mapping))
