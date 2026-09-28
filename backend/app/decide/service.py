"""DecisionService: typed answers for one evidence text, from the configured backend.

Pipeline per call: mask PII -> build the state (masked text plus entity TYPES only) -> cache
lookup -> split into chunks the backend can read -> backend -> merge chunks -> calibrate ->
cache and log. Any backend failure falls back to the rules backend, so the pipeline never
stops because a model is missing or the gateway is down.

The decision layer is one signal family (the answering backend's: rules is "lexical", like the
pattern rules; Laya is "laya"; the LLM backend is "llm"); its answers never confirm a claim
on their own, and the evidence text it reads is treated as adversarial.
"""

import asyncio
import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import get_args

import structlog
from pydantic import ValidationError

from app.core.config import Settings
from app.core.schemas import EntityType
from app.decide.backends.laya_backend import LayaUnavailable, load_laya_backend
from app.decide.backends.llm_backend import LlmBackend
from app.decide.backends.rules_backend import RulesBackend
from app.decide.base import DecisionBackend, DecisionBackendError
from app.decide.calibration import Calibration
from app.decide.chunking import merge_answers, split_into_chunks
from app.decide.questions import QUESTION_SET, QUESTION_SET_VERSION
from app.decide.types import BackendName, DecisionResult, Question
from app.infra.cache import ResponseCache, cache_key
from app.infra.llm import LlmClient
from app.tools.pii_mask import mask

logger = structlog.get_logger(__name__)

CACHE_NAMESPACE = "decide"
# Chunks overlap by this fraction of the backend's context so a split indicator is seen whole.
CHUNK_OVERLAP_RATIO = 0.1
_ENTITY_TYPES = frozenset(get_args(EntityType))


@dataclass(frozen=True, slots=True)
class DecisionStatus:
    """What the service runs, for health checks: configured backend vs. the one answering."""

    configured: BackendName
    active: BackendName
    model: str | None
    revision: str | None
    detail: str | None = None


class DecisionService:
    """Answers the VAJRANEX question set about evidence text.

    Args:
        backend: The configured backend (rules, Laya or LLM).
        fallback: Always-available backend used when `backend` fails (the rules backend).
        calibration: Fitted per-question parameters (identity when none apply).
        cache: Response cache; None disables caching.
        configured: Backend named in settings, when it differs from `backend` because it
            could not be loaded (reported by `status`).
        load_error: Why the configured backend could not be loaded.
    """

    def __init__(
        self,
        backend: DecisionBackend,
        *,
        fallback: DecisionBackend,
        calibration: Calibration | None = None,
        cache: ResponseCache | None = None,
        configured: BackendName | None = None,
        load_error: str | None = None,
    ) -> None:
        self._backend = backend
        self._fallback = fallback
        self._calibration = calibration or Calibration.identity()
        self._cache = cache
        self._status = DecisionStatus(
            configured=configured or backend.name,
            active=backend.name,
            model=backend.model,
            revision=backend.revision,
            detail=load_error,
        )

    @property
    def status(self) -> DecisionStatus:
        return self._status

    async def decide(
        self,
        text: str,
        entity_types: Sequence[str] = (),
        questions: Sequence[Question] = QUESTION_SET,
        *,
        allow_external: bool = True,
    ) -> DecisionResult:
        """Answer `questions` about `text`. Never raises for backend failures. Offline
        (`allow_external=False`) the LLM backend is not asked: the rules backend answers.

        Args:
            text: Raw evidence text; it is PII-masked here before any backend sees it.
            entity_types: Types of entities found in the evidence (e.g. "Phone", "URL");
                only the types are shared with the backend, never the values.
            questions: Question set, the VAJRANEX set by default.
        """
        started = time.perf_counter()
        state = build_state(text, entity_types)
        try:
            if not allow_external and self._backend.name == "llm":
                raise DecisionBackendError("offline mode: the LLM backend is external")
            result = await self._decide_with(self._backend, state, questions)
        except Exception as exc:  # any backend failure: rules answer instead
            logger.warning(
                "decision_backend_failed", backend=self._backend.name, error=type(exc).__name__
            )
            result = await self._decide_with(self._fallback, state, questions)
            result = result.model_copy(update={"fallback_from": self._backend.name})
        result = result.model_copy(
            update={"latency_ms": round((time.perf_counter() - started) * 1000, 1)}
        )
        logger.info(
            "decision",
            backend=result.backend,
            model=result.model,
            revision=result.revision,
            calibration=result.calibration_version,
            chunks=result.chunks,
            cache_hit=result.cache_hit,
            fallback_from=result.fallback_from,
            latency_ms=result.latency_ms,
        )
        return result

    async def _decide_with(
        self, backend: DecisionBackend, state: str, questions: Sequence[Question]
    ) -> DecisionResult:
        calibration_version = self._calibration.version_for(backend.model, backend.revision)
        key = cache_key(
            CACHE_NAMESPACE,
            QUESTION_SET_VERSION,
            json.dumps([q.model_dump() for q in questions], sort_keys=True),
            backend.name,
            backend.model or "",
            backend.revision or "",
            calibration_version or "",
            state,
        )
        cached = await self._cache_get(key)
        if cached is not None:
            return cached.model_copy(update={"cache_hit": True})
        chunks = self._chunks(backend, state)
        per_chunk = await backend.answer(chunks, questions)
        if len(per_chunk) != len(chunks) or any(
            set(answers) != {q.id for q in questions} for answers in per_chunk
        ):
            raise DecisionBackendError(f"{backend.name} returned an incomplete answer set")
        merged = merge_answers(per_chunk, questions)
        answers = {
            qid: self._calibration.apply(answer, backend.model, backend.revision)
            for qid, answer in merged.items()
        }
        result = DecisionResult(
            backend=backend.name,
            model=backend.model,
            revision=backend.revision,
            calibration_version=calibration_version,
            answers=answers,
            chunks=len(chunks),
        )
        await self._cache_put(key, result)
        return result

    def _chunks(self, backend: DecisionBackend, state: str) -> list[str]:
        if backend.context_tokens is None:
            return [state]
        overlap = int(backend.context_tokens * CHUNK_OVERLAP_RATIO)
        return split_into_chunks(state, backend.context_tokens, overlap, backend.count_tokens)

    async def _cache_get(self, key: str) -> DecisionResult | None:
        if self._cache is None:
            return None
        value = await asyncio.to_thread(self._cache.get, key)
        if value is None:
            return None
        try:
            return DecisionResult.model_validate(value)
        except ValidationError:
            return None  # an entry from an older format is simply recomputed

    async def _cache_put(self, key: str, result: DecisionResult) -> None:
        if self._cache is not None:
            value = result.model_dump(mode="json", exclude={"latency_ms", "cache_hit"})
            await asyncio.to_thread(self._cache.put, key, CACHE_NAMESPACE, value)


def build_state(text: str, entity_types: Sequence[str] = ()) -> str:
    """PII-masked text plus the sorted, distinct entity types (never entity values).

    Only known `EntityType` names are kept, so no free text can ride along with the types.
    """
    state = mask(text).text.strip()
    types = sorted(set(entity_types) & _ENTITY_TYPES)
    if types:
        state = f"{state}\n\nIdentifier types present: {', '.join(types)}"
    return state


async def create_decision_service(
    settings: Settings, llm: LlmClient, cache: ResponseCache | None
) -> DecisionService:
    """Build the service for `settings.decide_backend`.

    `laya` loads the pinned checkpoint in a worker thread (slow the first time: it downloads
    it). If that fails, the service runs on rules and reports why in `status`, so startup never
    fails because of the decision model.
    """
    rules = RulesBackend()
    calibration = Calibration.load()
    configured = settings.decide_backend
    if configured == "rules":
        return DecisionService(rules, fallback=rules, calibration=calibration, cache=cache)
    if configured == "llm":
        backend = LlmBackend(llm, settings.llm_extract_combo)
        return DecisionService(backend, fallback=rules, calibration=calibration, cache=cache)
    started = time.perf_counter()
    try:
        laya = await asyncio.to_thread(
            load_laya_backend,
            settings.laya_checkpoint,
            settings.laya_revision,
            settings.laya_device,
        )
    except LayaUnavailable as exc:
        logger.warning("decision_model_unavailable", backend="laya", reason=str(exc))
        return DecisionService(
            rules,
            fallback=rules,
            calibration=calibration,
            cache=cache,
            configured="laya",
            load_error=str(exc),
        )
    logger.info(
        "decision_model_loaded",
        backend="laya",
        model=laya.model,
        revision=laya.revision,
        load_seconds=round(time.perf_counter() - started, 1),
    )
    return DecisionService(laya, fallback=rules, calibration=calibration, cache=cache)
