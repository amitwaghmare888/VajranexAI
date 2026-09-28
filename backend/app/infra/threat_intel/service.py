"""Threat-intelligence lookups with every free-tier safeguard in one place.

For one (source, indicator) the service answers, in this order:
1. disabled: THREAT_INTEL_ENABLED is off, or the workspace is in offline mode (offline, an
   answer already in the 24 h cache is still used: it makes no call).
2. fixture: USE_FIXTURES answers from recorded responses (no key, quota or network needed).
3. not_configured: the source has no API key.
4. cached: the same answer within 24 h (SQLite response cache, keyed by source and the
   normalised indicator).
5. circuit_open: 3 consecutive failures skip the source for 5 minutes.
6. over_budget: 90 % of the daily or monthly quota is used.
7. rate_limited: the per-minute limit is reached (the call is not made, not delayed).
8. ok / not_found / error: a live call with an 8 s timeout.
Every path returns a `TiResult`; nothing raises, so a lookup can never break an investigation.
"""

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import timedelta
from functools import cache
from pathlib import Path
from typing import Any

import httpx2
import structlog
import yaml  # type: ignore[import-untyped]
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.core.clock import Clock, system_clock
from app.core.config import Settings
from app.core.normalize import canonical_url, normalize_phone
from app.infra.cache import ResponseCache, cache_key
from app.infra.rate_limit import SlidingWindowRateLimiter
from app.infra.threat_intel.sources import HTTP_NOT_FOUND, SOURCES, Source
from app.infra.threat_intel.types import (
    Assessment,
    BudgetPeriod,
    IndicatorType,
    LookupStatus,
    SourceMode,
    SourceName,
    TiResult,
    unknown,
)
from app.repositories.ti_usage import Counter, TiUsageRepository

logger = structlog.get_logger(__name__)

CONFIG_FILE = Path(__file__).with_name("config.yaml")
CACHE_NAMESPACE = "ti"
URL_SOURCES: tuple[SourceName, ...] = ("virustotal", "safe_browsing", "urlhaus", "ipqs_url")
DOMAIN_SOURCES: tuple[SourceName, ...] = ("virustotal", "urlhaus")
HTTP_OK = 200
HTTP_TOO_MANY = 429


@cache
def load_config(path: Path = CONFIG_FILE) -> dict[str, Any]:
    config: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return config


@dataclass
class _Breaker:
    failures: int = 0
    open_until: float = 0.0


@dataclass(frozen=True, slots=True)
class SourceStatus:
    """What Settings shows for a source (never the key)."""

    source: SourceName
    configured: bool
    circuit_open: bool
    budget: int
    budget_period: BudgetPeriod
    used: int
    over_budget: bool  # at the share of the budget where lookups stop
    cache_hits: int
    failures: int
    mode: SourceMode


@dataclass
class ThreatIntelService:
    settings: Settings
    engine: Engine
    transport: httpx2.AsyncBaseTransport | None = None
    clock: Clock = system_clock
    _breakers: dict[str, _Breaker] = field(default_factory=dict)
    _limiters: dict[str, SlidingWindowRateLimiter] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._config = load_config()
        self._cache = ResponseCache(self.engine)
        self._http = httpx2.AsyncClient(
            timeout=self._config["timeout_seconds"], transport=self.transport
        )
        for name in SOURCES:
            per_minute = self._config["sources"][name]["per_minute"]
            self._limiters[name] = SlidingWindowRateLimiter(
                limit=per_minute, window_seconds=60, clock=self.clock
            )
            self._breakers[name] = _Breaker()

    async def aclose(self) -> None:
        await self._http.aclose()

    @property
    def enabled(self) -> bool:
        return self.settings.threat_intel_enabled

    def configured(self, source: SourceName) -> bool:
        key = getattr(self.settings, SOURCES[source].key_setting)
        return bool(key.get_secret_value())

    def answering(
        self, sources: tuple[SourceName, ...], *, allow_external: bool = True
    ) -> list[SourceName]:
        """The sources among `sources` that can answer a new lookup now (on, and a key or
        fixtures). Used for progress messages; `lookup` still decides per call."""
        if not self.enabled or not allow_external:
            return []
        return [s for s in sources if self.settings.use_fixtures or self.configured(s)]

    async def lookup_url(self, url: str, *, allow_external: bool = True) -> list[TiResult]:
        """Every URL source, in parallel."""
        return list(
            await asyncio.gather(
                *(self.lookup(s, "url", url, allow_external=allow_external) for s in URL_SOURCES)
            )
        )

    async def lookup_domain(self, domain: str, *, allow_external: bool = True) -> list[TiResult]:
        return list(
            await asyncio.gather(
                *(
                    self.lookup(s, "domain", domain, allow_external=allow_external)
                    for s in DOMAIN_SOURCES
                )
            )
        )

    async def lookup(
        self,
        source: SourceName,
        kind: IndicatorType,
        indicator: str,
        *,
        allow_external: bool = True,
    ) -> TiResult:
        """One source's verdict on one indicator (see the module docstring for the order)."""
        spec = SOURCES[source]
        value = _normalise(kind, indicator)
        if kind not in spec.kinds or value is None:
            return unknown(source, kind, indicator, "error", "unsupported indicator")
        if not self.enabled:
            return unknown(source, kind, value, "disabled", "threat intelligence is off")
        key = cache_key(CACHE_NAMESPACE, source, kind, value)
        if not allow_external:
            offline = unknown(
                source, kind, value, "disabled", "offline mode: external calls are off"
            )
            return self._cached(spec, kind, value, key) or offline
        if self.settings.use_fixtures:
            return self._fixture(spec, kind, value)
        if not self.configured(source):
            return unknown(source, kind, value, "not_configured", "no API key configured")
        cached = self._cached(spec, kind, value, key)
        if cached is not None:
            return cached
        blocked = self._blocked(source)
        if blocked is not None:
            return unknown(source, kind, value, blocked, _BLOCKED_REASON[blocked])
        return await self._live(spec, kind, value, key)

    async def _live(self, spec: Source, kind: IndicatorType, value: str, key: str) -> TiResult:
        secret = getattr(self.settings, spec.key_setting).get_secret_value()
        started = time.perf_counter()
        self._count(spec.name, "calls")
        try:
            response = await spec.request(self._http, secret, kind, value)
            if response.status_code == HTTP_TOO_MANY:
                raise _SourceError("rate limited by the provider")
            if response.status_code not in (HTTP_OK, HTTP_NOT_FOUND):
                raise _SourceError(f"HTTP {response.status_code}")
            body = response.json() if response.content else {}
            cfg = self._config["sources"][spec.name]
            assessment = spec.parse(response.status_code, body, kind, value, cfg)
        except (httpx2.HTTPError, _SourceError, KeyError, ValueError, TypeError) as exc:
            self._failed(spec.name)
            reason = str(exc) if isinstance(exc, _SourceError) else type(exc).__name__
            logger.warning("threat_intel_failed", source=spec.name, reason=reason)
            return unknown(spec.name, kind, value, "error", reason)
        self._breakers[spec.name] = _Breaker()
        latency = round((time.perf_counter() - started) * 1000, 1)
        status: LookupStatus = "not_found" if response.status_code == HTTP_NOT_FOUND else "ok"
        self._cache.put(key, CACHE_NAMESPACE, _assessment_json(assessment))
        logger.info(
            "threat_intel_lookup", source=spec.name, verdict=assessment.verdict, latency_ms=latency
        )
        return _result(spec, kind, value, assessment, status, latency)

    def _fixture(self, spec: Source, kind: IndicatorType, value: str) -> TiResult:
        recorded = _fixtures(self.settings.ti_fixtures_dir, spec.name).get(value)
        if recorded is None:
            return unknown(spec.name, kind, value, "fixture", "no recorded response")
        cfg = self._config["sources"][spec.name]
        assessment = spec.parse(recorded["status"], recorded["body"], kind, value, cfg)
        status: LookupStatus = "not_found" if recorded["status"] == HTTP_NOT_FOUND else "fixture"
        return _result(spec, kind, value, assessment, status)

    def _cached(self, spec: Source, kind: IndicatorType, value: str, key: str) -> TiResult | None:
        hours = self._config["cache_ttl_hours"]
        cached = self._cache.get(key, max_age=timedelta(hours=hours))
        if cached is None:
            return None
        self._count(spec.name, "cache_hits")
        return _result(spec, kind, value, Assessment(**cached), "cached")

    def _blocked(self, source: SourceName) -> LookupStatus | None:
        breaker = self._breakers[source]
        if breaker.open_until > time.monotonic():
            return "circuit_open"
        budget = self._config["sources"][source]["budget"]
        used = self._used(source)
        if used >= budget["count"] * self._config["budget_stop_share"]:
            return "over_budget"
        if self._limiters[source].hit(source) is not None:
            return "rate_limited"
        return None

    def _failed(self, source: SourceName) -> None:
        self._count(source, "failures")
        breaker = self._breakers[source]
        breaker.failures += 1
        if breaker.failures >= self._config["circuit_failures"]:
            breaker.open_until = time.monotonic() + self._config["circuit_open_seconds"]
            breaker.failures = 0
            logger.warning("threat_intel_circuit_open", source=source)

    def period(self, source: SourceName) -> str:
        """Budget period of `source` now: "YYYY-MM-DD" (daily) or "YYYY-MM" (monthly)."""
        now = self.clock()
        daily = self._config["sources"][source]["budget"]["period"] == "day"
        return now.strftime("%Y-%m-%d" if daily else "%Y-%m")

    def _group(self, source: SourceName) -> list[str]:
        """Sources sharing `source`'s budget (IPQS URL and phone share one account)."""
        shared = self._config["sources"][source]["budget"].get("shared_with")
        if shared is None:
            return [source]
        return [
            name
            for name, cfg in self._config["sources"].items()
            if cfg["budget"].get("shared_with") == shared
        ]

    def _used(self, source: SourceName) -> int:
        try:
            with Session(self.engine) as session:
                return TiUsageRepository(session).calls(self._group(source), self.period(source))
        except SQLAlchemyError:
            return 0

    def _count(self, source: SourceName, counter: Counter) -> None:
        try:
            with Session(self.engine) as session:
                TiUsageRepository(session).add(source, self.period(source), counter)
                session.commit()
        except SQLAlchemyError as exc:
            logger.warning("threat_intel_usage_not_recorded", error=type(exc).__name__)

    def status(self) -> list[SourceStatus]:
        """Per-source configuration, circuit, usage against budget and cache hits (for Settings)."""
        mode: SourceMode = (
            "disabled"
            if not self.enabled
            else ("fixtures" if self.settings.use_fixtures else "live")
        )
        rows = []
        with Session(self.engine) as session:
            usage = TiUsageRepository(session)
            for name in SOURCES:
                budget = self._config["sources"][name]["budget"]
                row = usage.row(name, self.period(name))
                used = usage.calls(self._group(name), self.period(name))
                rows.append(
                    SourceStatus(
                        source=name,
                        configured=self.configured(name),
                        circuit_open=self._breakers[name].open_until > time.monotonic(),
                        budget=int(budget["count"]),
                        budget_period=budget["period"],
                        used=used,
                        over_budget=used >= budget["count"] * self._config["budget_stop_share"],
                        cache_hits=row.cache_hits if row else 0,
                        failures=row.failures if row else 0,
                        mode=mode,
                    )
                )
        return rows


class _SourceError(Exception):
    """A source answered, but not with something we can use."""


_BLOCKED_REASON: dict[LookupStatus, str] = {
    "circuit_open": "skipped for 5 minutes after repeated failures",
    "over_budget": "90% of the free quota is used",
    "rate_limited": "per-minute limit reached",
}


@cache
def _fixtures(folder: Path, source: str) -> dict[str, Any]:
    path = folder / f"{source}.json"
    if not path.is_file():
        return {}
    recorded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return recorded


def _normalise(kind: IndicatorType, indicator: str) -> str | None:
    if kind == "url":
        return canonical_url(indicator)
    if kind == "phone":
        return normalize_phone(indicator)
    return indicator.strip().lower() or None


def _assessment_json(assessment: Assessment) -> dict[str, Any]:
    return {
        "verdict": assessment.verdict,
        "score": assessment.score,
        "raw_ref": assessment.raw_ref,
        "detail": assessment.detail,
    }


def _result(
    spec: Source,
    kind: IndicatorType,
    value: str,
    assessment: Assessment,
    status: LookupStatus,
    latency_ms: float | None = None,
) -> TiResult:
    return TiResult(
        source=spec.name,
        indicator_type=kind,
        indicator=value,
        verdict=assessment.verdict,
        score=assessment.score,
        raw_ref=assessment.raw_ref,
        status=status,
        detail=assessment.detail,
        latency_ms=latency_ms,
    )
