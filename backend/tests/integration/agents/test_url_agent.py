"""URL agent with fixture-backed threat intelligence (no network)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, select

from app.agents.base import AgentContext, AgentTools
from app.agents.url_agent import TI_OFF, UrlAgent, _a_records
from app.core.config import Settings
from app.core.schemas import AgentFinding, EvidenceItem
from app.infra.database import create_db_engine
from app.infra.isolated import run_parser
from app.infra.storage import EvidenceStore
from app.infra.threat_intel import ThreatIntelService, TiResult
from app.orchestrator.provenance import Provenance
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Artifact, ToolRun
from tests.helpers import fake_llm, rules_decisions, seed_case

LOOKALIKE = "http://sbi-kyc-update.in/login"


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'url.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _ti(engine: Engine, tmp_path: Path, **overrides: object) -> ThreatIntelService:
    values: dict[str, object] = {
        "_env_file": None,
        "jwt_secret": "x" * 40,
        "secret_key_file": tmp_path / "k",
        "threat_intel_enabled": True,
        "use_fixtures": True,
        **overrides,
    }
    return ThreatIntelService(Settings(**values), engine)  # type: ignore[arg-type]


async def _run(
    engine: Engine, tmp_path: Path, url: str, ti: ThreatIntelService, allow: bool = True
) -> tuple[AgentFinding, list[str], Session]:
    session = Session(engine, expire_on_commit=False)
    request = seed_case(session, [url])
    evidence = EvidenceItem(
        id="unused", case_id=request.case_id, kind="url", sha256="0" * 64, source_name=url, text=url
    )
    row = EvidenceRepository(session).list_for_case(request.workspace_id, request.case_id)[0]
    evidence = evidence.model_copy(update={"id": row.id})
    tools = AgentTools(files=EvidenceStore(tmp_path), parse=run_parser, threat_intel=ti)
    ctx = AgentContext(
        session,
        Provenance(session, request),
        fake_llm(None),
        rules_decisions(),
        tools=tools,
        allow_external=allow,
    )
    finding = await UrlAgent().run(evidence, ctx)
    session.commit()
    return finding, ctx.notes, session


async def test_a_lookalike_phishing_link(engine: Engine, tmp_path: Path) -> None:
    ti = _ti(engine, tmp_path)

    finding, notes, session = await _run(engine, tmp_path, LOOKALIKE, ti)

    signals = {s.name: (s.family, s.confidence, s.severity) for s in finding.signals}
    assert signals == {
        "url:login_keywords": ("url_heuristic", 0.4, "MEDIUM"),
        "url:brand_lookalike": ("url_heuristic", 0.75, "HIGH"),
        "ti_url:virustotal": ("virustotal", 0.9, "HIGH"),
        "ti_url:safe_browsing": ("safe_browsing", 0.95, "HIGH"),
        "ti_url:urlhaus": ("urlhaus", 0.9, "HIGH"),
        "ti_url:ipqs_url": ("ipqs_url", 0.95, "HIGH"),
        "ti_ip:abuseipdb": ("abuseipdb", 1.0, "HIGH"),
    }
    entities = {(e.type, e.value) for e in finding.entities}
    assert entities == {
        ("URL", LOOKALIKE),
        ("Domain", "sbi-kyc-update.in"),
        ("IP", "203.0.113.45"),
    }
    assert {(r.src.type, r.rel, r.dst.type) for r in finding.relations} == {
        ("URL", "HOSTED_ON", "Domain"),
        ("Domain", "RESOLVES_TO", "IP"),
    }
    assert all(r.artifact_id for r in finding.relations)
    [ip] = [e for e in finding.entities if e.type == "IP"]
    source = session.get(Artifact, ip.artifact_id)  # the IP cites the answer that named it
    assert source is not None
    assert (source.kind, source.payload_json["source"]) == ("ti_verdict", "virustotal")
    assert source.payload_json["detail"]["a_records"] == ["203.0.113.45"]
    [hint] = finding.stage_hints
    assert (hint.stage, hint.confidence) == ("S3_PHISHING_DELIVERY", 0.95)
    runs = session.exec(select(ToolRun).where(ToolRun.tool == "threat_intel")).all()
    assert len(runs) == 7  # 4 URL sources, VirusTotal and URLhaus for the domain, AbuseIPDB
    verdict = session.exec(select(Artifact).where(Artifact.kind == "ti_verdict")).first()
    assert verdict is not None
    assert verdict.evidence_sha256 is not None  # tied to the evidence it came from
    assert notes == []
    session.close()
    await ti.aclose()


async def test_sources_that_cannot_answer_become_limitations(
    engine: Engine, tmp_path: Path
) -> None:
    ti = _ti(engine, tmp_path, use_fixtures=False)  # enabled, but no keys

    finding, notes, session = await _run(engine, tmp_path, LOOKALIKE, ti)

    assert {s.family for s in finding.signals} == {"url_heuristic"}
    assert "VirusTotal: not configured (no API key)." in notes
    assert "Google Safe Browsing: not configured (no API key)." in notes
    session.close()
    await ti.aclose()


async def test_offline_mode_makes_no_lookup(engine: Engine, tmp_path: Path) -> None:
    ti = _ti(engine, tmp_path)

    finding, notes, session = await _run(engine, tmp_path, LOOKALIKE, ti, allow=False)

    assert not [s for s in finding.signals if s.name.startswith("ti_")]
    assert notes == [TI_OFF]
    session.close()
    await ti.aclose()


def test_recorded_dns_answers_keep_only_valid_ips() -> None:
    answer = TiResult(
        "virustotal", "domain", "x.in", "clean", 0.0, None, "ok",
        {"a_records": ["203.0.113.9", "not-an-ip", "203.0.113.9", "2001:db8::1"]},
    )  # fmt: skip

    assert _a_records([(answer, "art-1")]) == [("203.0.113.9", "art-1"), ("2001:db8::1", "art-1")]
