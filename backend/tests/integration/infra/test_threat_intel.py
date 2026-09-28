"""Threat-intelligence service: fixtures, safeguards and live calls through a mock transport."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel

from app.core.config import Settings
from app.infra.database import create_db_engine
from app.infra.threat_intel.service import ThreatIntelService
from app.repositories.models import TiUsage
from app.repositories.ti_usage import TiUsageRepository

PHISH = "http://testsafebrowsing.appspot.com/s/phishing.html"
VT_KEY = "vt-test-key-" + "0" * 52


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'ti.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "jwt_secret": "x" * 40,
        "secret_key_file": tmp_path / "k",
        "threat_intel_enabled": True,
        "use_fixtures": False,  # live paths, whatever the developer's environment says
        **overrides,
    }
    return Settings(**values)


def _service(
    engine: Engine,
    tmp_path: Path,
    handler: Callable[[httpx2.Request], httpx2.Response] | None = None,
    **overrides: Any,
) -> tuple[ThreatIntelService, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def record(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return handler(request) if handler else httpx2.Response(500)

    service = ThreatIntelService(
        _settings(tmp_path, **overrides), engine, transport=httpx2.MockTransport(record)
    )
    return service, requests


def _vt_answer(malicious: int) -> Callable[[httpx2.Request], httpx2.Response]:
    stats = {"malicious": malicious, "suspicious": 0, "harmless": 60, "undetected": 10}
    body = {"data": {"attributes": {"last_analysis_stats": stats}}}
    return lambda request: httpx2.Response(200, json=body)


async def test_fixtures_give_one_verdict_per_source(engine: Engine, tmp_path: Path) -> None:
    service, requests = _service(engine, tmp_path, use_fixtures=True)

    results = {r.source: r for r in await service.lookup_url(PHISH)}

    assert {s: (r.verdict, r.score, r.status) for s, r in results.items()} == {
        "virustotal": ("malicious", 0.9, "fixture"),
        "safe_browsing": ("malicious", 0.95, "fixture"),
        "urlhaus": ("clean", 0.0, "fixture"),
        "ipqs_url": ("malicious", 1.0, "fixture"),
    }
    assert results["safe_browsing"].detail["threats"] == ["SOCIAL_ENGINEERING"]
    assert results["virustotal"].raw_ref.startswith("https://www.virustotal.com/gui/url/")
    assert requests == []  # fixtures never touch the network
    await service.aclose()


async def test_phone_and_ip_fixtures(engine: Engine, tmp_path: Path) -> None:
    service, _ = _service(engine, tmp_path, use_fixtures=True)

    voip = await service.lookup("ipqs_phone", "phone", "+91 91234 56789")
    abusive = await service.lookup("abuseipdb", "ip", "203.0.113.45")
    unknown = await service.lookup("ipqs_phone", "phone", "+91 90000 99999")

    assert (voip.verdict, voip.score, voip.detail["voip"]) == ("suspicious", 0.78, True)
    assert (abusive.verdict, abusive.score) == ("malicious", 1.0)
    assert (unknown.verdict, unknown.detail["reason"]) == ("unknown", "no recorded response")
    await service.aclose()


async def test_off_offline_and_missing_keys_answer_unknown(engine: Engine, tmp_path: Path) -> None:
    off, _ = _service(engine, tmp_path, threat_intel_enabled=False)
    on, requests = _service(engine, tmp_path)

    disabled = await off.lookup("virustotal", "url", PHISH)
    offline = await on.lookup("virustotal", "url", PHISH, allow_external=False)
    no_key = await on.lookup("virustotal", "url", PHISH)

    assert (disabled.verdict, disabled.status) == ("unknown", "disabled")
    assert offline.detail["reason"] == "offline mode: external calls are off"
    assert (no_key.verdict, no_key.status) == ("unknown", "not_configured")
    assert requests == []
    await off.aclose()
    await on.aclose()


async def test_live_call_sends_the_key_in_a_header_and_is_cached(
    engine: Engine, tmp_path: Path
) -> None:
    service, requests = _service(engine, tmp_path, _vt_answer(4), virustotal_api_key=VT_KEY)

    first = await service.lookup("virustotal", "url", PHISH)
    second = await service.lookup("virustotal", "url", PHISH)

    assert (first.verdict, first.score, first.status) == ("malicious", 0.9, "ok")
    assert first.latency_ms is not None
    assert (second.verdict, second.status) == ("malicious", "cached")
    assert len(requests) == 1
    assert requests[0].headers["x-apikey"] == VT_KEY
    assert VT_KEY not in str(requests[0].url)
    [status] = [s for s in service.status() if s.source == "virustotal"]
    assert (status.used, status.cache_hits, status.configured) == (1, 1, True)
    assert VT_KEY not in repr(service.status())
    await service.aclose()


async def test_offline_mode_answers_from_the_cache_without_a_call(
    engine: Engine, tmp_path: Path
) -> None:
    service, requests = _service(engine, tmp_path, _vt_answer(4), virustotal_api_key=VT_KEY)
    await service.lookup("virustotal", "url", PHISH)

    cached = await service.lookup("virustotal", "url", PHISH, allow_external=False)
    uncached = await service.lookup("virustotal", "domain", "example.in", allow_external=False)

    assert (cached.verdict, cached.status) == ("malicious", "cached")
    assert (uncached.status, uncached.detail["reason"]) == (
        "disabled",
        "offline mode: external calls are off",
    )
    assert len(requests) == 1  # only the first, online lookup
    await service.aclose()


async def test_the_budget_stops_at_ninety_percent(engine: Engine, tmp_path: Path) -> None:
    service, requests = _service(engine, tmp_path, _vt_answer(0), virustotal_api_key=VT_KEY)
    with Session(engine) as session:
        session.add(TiUsage(source="virustotal", period=service.period("virustotal"), calls=450))
        session.commit()

    result = await service.lookup("virustotal", "url", PHISH)

    assert (result.verdict, result.status) == ("unknown", "over_budget")
    assert requests == []
    await service.aclose()


async def test_status_reports_a_source_over_budget(engine: Engine, tmp_path: Path) -> None:
    service, _ = _service(engine, tmp_path, virustotal_api_key=VT_KEY)
    with Session(engine) as session:
        session.add(TiUsage(source="virustotal", period=service.period("virustotal"), calls=450))
        session.commit()

    [vt] = [s for s in service.status() if s.source == "virustotal"]

    assert (vt.used, vt.over_budget) == (450, True)
    await service.aclose()


async def test_ipqs_url_and_phone_share_one_monthly_budget(engine: Engine, tmp_path: Path) -> None:
    service, requests = _service(engine, tmp_path, ipqs_api_key="k" * 32)
    with Session(engine) as session:
        period = service.period("ipqs_url")
        assert len(period) == 7  # monthly: YYYY-MM
        session.add(TiUsage(source="ipqs_url", period=period, calls=600))
        session.add(TiUsage(source="ipqs_phone", period=period, calls=300))
        session.commit()

    result = await service.lookup("ipqs_phone", "phone", "+91 98765 43210")

    assert result.status == "over_budget"
    assert requests == []
    await service.aclose()


async def test_per_minute_limit(engine: Engine, tmp_path: Path) -> None:
    service, requests = _service(engine, tmp_path, _vt_answer(0), virustotal_api_key=VT_KEY)

    results = [
        await service.lookup("virustotal", "domain", f"site{i}.example.in") for i in range(5)
    ]

    assert [r.status for r in results] == ["ok", "ok", "ok", "ok", "rate_limited"]
    assert len(requests) == 4  # VirusTotal free tier: 4 per minute
    await service.aclose()


async def test_three_failures_open_the_circuit(engine: Engine, tmp_path: Path) -> None:
    service, requests = _service(
        engine, tmp_path, lambda request: httpx2.Response(503), abuseipdb_api_key="a" * 80
    )

    results = [await service.lookup("abuseipdb", "ip", f"203.0.113.{i}") for i in range(4)]

    assert [r.status for r in results] == ["error", "error", "error", "circuit_open"]
    assert results[0].detail["reason"] == "HTTP 503"
    assert len(requests) == 3
    with Session(engine) as session:
        row = TiUsageRepository(session).row("abuseipdb", service.period("abuseipdb"))
        assert row is not None
        assert row.failures == 3
    await service.aclose()


async def test_timeouts_and_bad_answers_are_unknown(engine: Engine, tmp_path: Path) -> None:
    def timeout(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("slow", request=request)

    slow, _ = _service(engine, tmp_path, timeout, google_safe_browsing_api_key="g" * 39)
    garbled, _ = _service(
        engine,
        tmp_path,
        lambda request: httpx2.Response(200, json={"unexpected": True}),
        abuseipdb_api_key="a" * 80,
    )

    timed_out = await slow.lookup("safe_browsing", "url", PHISH)
    bad = await garbled.lookup("abuseipdb", "ip", "198.51.100.7")

    assert (timed_out.verdict, timed_out.status, timed_out.detail["reason"]) == (
        "unknown",
        "error",
        "ReadTimeout",
    )
    assert (bad.verdict, bad.status) == ("unknown", "error")
    await slow.aclose()
    await garbled.aclose()


async def test_keys_travel_in_headers_or_bodies_never_in_urls(
    engine: Engine, tmp_path: Path
) -> None:
    keys = {
        "google_safe_browsing_api_key": "GSB" + "g" * 36,
        "urlhaus_auth_key": "UH" + "u" * 30,
        "abuseipdb_api_key": "AB" + "a" * 78,
        "ipqs_api_key": "IQ" + "i" * 30,
    }
    service, requests = _service(
        engine, tmp_path, lambda request: httpx2.Response(200, json={}), **keys
    )

    await service.lookup_url(PHISH)
    await service.lookup("abuseipdb", "ip", "198.51.100.7")
    await service.lookup("ipqs_phone", "phone", "+91 98765 43210")

    assert len(requests) == 5
    for request in requests:
        for key in keys.values():
            assert key not in str(request.url)
    await service.aclose()
