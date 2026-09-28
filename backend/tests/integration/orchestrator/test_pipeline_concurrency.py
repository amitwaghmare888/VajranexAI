"""The agents node under slow and hanging external calls, and against the sequential results."""

import asyncio
import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TypeVar

import httpx2
import pytest
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, select

from app.core.config import Settings
from app.infra.database import create_db_engine
from app.infra.llm import LlmClient, LlmConfig, LlmResult
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.build import PipelineDeps, build_pipeline
from app.repositories.models import ToolRun
from tests.helpers import fake_llm, rules_decisions, seed_case
from tests.pipeline_snapshot import (
    SNAPSHOT_FILE,
    SNAPSHOT_LLM_REPLY,
    SNAPSHOT_TEXTS,
    snapshot,
)

T = TypeVar("T", bound=BaseModel)
LINK_TEXT = "Pay the fee now at http://sbi-kyc-update.in/login or call +91 98765 43210."
MARGIN_SECONDS = 1.0


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'conc.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "jwt_secret": "x" * 40,
        "secret_key_file": tmp_path / "k",
        "threat_intel_enabled": True,
        "use_fixtures": True,
        **overrides,
    }
    return Settings(**values)


class Events:
    """Records what the pipeline emits."""

    def __init__(self) -> None:
        self.items: list[tuple[str, str, str, int | None, dict[str, Any] | None]] = []

    async def __call__(
        self,
        node: str,
        status: str,
        message: str,
        *,
        duration_ms: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        self.items.append((node, status, message, duration_ms, data))

    def duration(self, node: str) -> float:
        return next(i[3] for i in self.items if i[0] == node and i[1] == "succeeded") / 1000


class HangingLlm(LlmClient):
    """An enabled client whose calls never return and ignore their own timeout."""

    async def structured(
        self,
        task: str,
        text: str,
        schema: type[T],
        combo: str | None = None,
        *,
        allow_external: bool = True,
    ) -> LlmResult[T]:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")


async def _run(
    engine: Engine, settings: Settings, llm: LlmClient, texts: list[str], ti: ThreatIntelService
) -> tuple[Session, Any, dict[str, Any], Events]:
    deps = PipelineDeps(settings=settings, llm=llm, decisions=rules_decisions(), threat_intel=ti)
    events = Events()
    session = Session(engine, expire_on_commit=False)
    request = seed_case(session, texts)
    report = await build_pipeline(deps, node_timeout_seconds=60).run(
        session,
        request,
        events,  # type: ignore[arg-type]
    )
    return session, request, report, events


def _tool_meta(session: Session, tool: str) -> list[dict[str, Any]]:
    rows = session.exec(select(ToolRun).where(ToolRun.tool == tool)).all()
    return [row.meta_json for row in rows]


async def test_results_and_claims_match_the_sequential_implementation(
    engine: Engine, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    ti = ThreatIntelService(settings, engine)

    session, request, report, _ = await _run(
        engine, settings, fake_llm(SNAPSHOT_LLM_REPLY), SNAPSHOT_TEXTS, ti
    )

    # Taken from the sequential agents node (main at e91bd4d) with the same inputs.
    expected = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    assert snapshot(session, request, report) == expected
    session.close()


async def test_a_hanging_llm_costs_no_more_than_the_extraction_timeout(
    engine: Engine, tmp_path: Path
) -> None:
    settings = _settings(tmp_path, llm_enabled=True, llm_extract_timeout_seconds=0.3)
    llm = HangingLlm(LlmConfig.from_settings(settings))
    ti = ThreatIntelService(settings, engine)

    started = time.monotonic()
    session, _, report, events = await _run(engine, settings, llm, [LINK_TEXT], ti)

    assert events.duration("agents") < 0.3 + MARGIN_SECONDS
    assert time.monotonic() - started < 0.3 + 2 * MARGIN_SECONDS
    [meta] = _tool_meta(session, "llm_extraction")
    assert (meta["outcome"], meta["llm_used"]) == ("timeout", False)
    assert any("LLM extraction did not answer" in item for item in report["limitations"])
    # The local results and the link checks are all there.
    statements = " ".join(c["statement"] for c in report["claims"])
    assert "sbi-kyc-update[.]in" in statements  # heuristics still flag the link
    session.close()
    await llm.aclose()


async def test_a_slow_threat_intel_source_is_cancelled_at_the_budget(
    engine: Engine, tmp_path: Path
) -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        if "virustotal" in request.url.host:
            await asyncio.sleep(30)
        return httpx2.Response(200, json={})  # Safe Browsing: no match, clean

    settings = _settings(
        tmp_path,
        use_fixtures=False,
        virustotal_api_key="vt-test-key",
        google_safe_browsing_api_key="sb-test-key",
        agents_enrichment_budget_seconds=0.5,
    )
    ti = ThreatIntelService(settings, engine, transport=httpx2.MockTransport(handler))

    session, _, report, events = await _run(engine, settings, fake_llm(None), [LINK_TEXT], ti)

    assert events.duration("agents") < 0.5 + MARGIN_SECONDS
    statuses = {(m["status"], m["verdict"]) for m in _tool_meta(session, "threat_intel")}
    assert ("timeout", "unknown") in statuses  # VirusTotal, url and domain
    assert ("ok", "clean") in statuses  # Safe Browsing answered in time
    assert any(item.startswith("VirusTotal: timed out") for item in report["limitations"])
    session.close()
    await ti.aclose()


async def test_the_agents_step_reports_sub_progress_without_identifiers(
    engine: Engine, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    ti = ThreatIntelService(settings, engine)

    session, _, _, events = await _run(
        engine, settings, fake_llm(SNAPSHOT_LLM_REPLY), SNAPSHOT_TEXTS, ti
    )

    progress = [(msg, data) for node, status, msg, _, data in events.items if status == "progress"]
    assert progress == [
        ("Scanning text", {"done": 0, "total": 2}),
        ("Scanning text", {"done": 1, "total": 2}),
        ("LLM extraction", None),
        (
            "Checking 3 links: VirusTotal, Google Safe Browsing, URLhaus, IPQualityScore URL",
            None,
        ),
        ("Waiting for LLM extraction", None),
    ]
    assert all(node == "agents" for node, status, *_ in events.items if status == "progress")
    stage = next(i[4] for i in events.items if i[0] == "classify_stage" and i[1] == "succeeded")
    assert stage == {
        "stage": {"current": "S7_FINANCIAL_EXPLOITATION", "reached": stage["stage"]["reached"]}
    }
    assert "S7_FINANCIAL_EXPLOITATION" in stage["stage"]["reached"]
    session.close()
