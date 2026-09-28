"""Golden case: a phishing message with a look-alike bank link and Google's Safe Browsing test
page, with threat-intelligence fixtures and with threat intelligence off (no keys needed)."""

import json
import time
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, SQLModel

from app.core.config import Settings
from app.infra.database import create_db_engine
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.build import PipelineDeps, build_pipeline
from app.repositories.claims import ClaimRepository
from tests.helpers import fake_llm, noop_emit, rules_decisions, seed_case

CASE_DIR = Path(__file__).with_name("phishing_link_case")
MESSAGE = (CASE_DIR / "message.txt").read_text(encoding="utf-8")
EXPECTED: dict[str, Any] = json.loads((CASE_DIR / "expected.json").read_text(encoding="utf-8"))
MAX_SECONDS = 45  # reliability-jobs skill: golden case with fixtures


async def _run(tmp_path: Path, threat_intel: bool) -> tuple[dict[str, Any], list[list[Any]], float]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'golden.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    settings = Settings(
        _env_file=None,
        secret_key_file=tmp_path / "k",
        jwt_secret="x" * 40,
        threat_intel_enabled=threat_intel,
        use_fixtures=True,
    )
    ti = ThreatIntelService(settings, engine)
    deps = PipelineDeps(
        settings=settings, llm=fake_llm(None), decisions=rules_decisions(), threat_intel=ti
    )
    with Session(engine) as session:
        request = seed_case(session, [MESSAGE], title="Golden phishing link")
        started = time.perf_counter()
        report = await build_pipeline(deps, node_timeout_seconds=30).run(
            session, request, noop_emit
        )  # type: ignore[arg-type]
        elapsed = time.perf_counter() - started
        repo = ClaimRepository(session)
        claims = [
            [
                c.template_id,
                c.status,
                c.confidence,
                sorted({s.family for s in repo.supports_for(request.workspace_id, c.id)}),
            ]
            for c in repo.list_for_run(request.workspace_id, request.run_id)
        ]
    await ti.aclose()
    engine.dispose()
    return report, claims, elapsed


@pytest.mark.parametrize("variant", ["with_threat_intel", "offline"])
async def test_golden_phishing_link_case(tmp_path: Path, variant: str) -> None:
    expected = EXPECTED[variant]

    report, claims, elapsed = await _run(tmp_path, threat_intel=variant == "with_threat_intel")

    identifiers = {(i["type"], i["value"]) for i in report["identifiers"]}
    wanted = EXPECTED["identifiers"] + expected["extra_identifiers"]
    assert {tuple(i) for i in wanted} <= identifiers
    assert sorted(claims, key=str) == sorted(expected["claims"], key=str)
    confirmed = [c for c in claims if c[1] == "CONFIRMED"]
    assert confirmed
    assert all(len(families) >= 2 for *_, families in confirmed)
    assert report["reached_stages"] == expected["reached_stages"]
    assert report["current_stage"]["id"] == expected["current_stage"]
    assert [(p["id"], p["probability"]) for p in report["predicted_next"]] == [
        tuple(p) for p in expected["predicted_next"]
    ]
    assert report["risk_level"] == expected["risk_level"]
    assert elapsed < MAX_SECONDS
