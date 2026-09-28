"""Text agent end to end on a real database with rules decisions and a fake LLM gateway."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, select

from app.agents.base import AgentContext
from app.agents.text_agent import TextAgent
from app.core.schemas import EvidenceItem
from app.infra.database import create_db_engine
from app.orchestrator.provenance import Provenance
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Artifact, ToolRun
from tests.helpers import fake_llm, rules_decisions, seed_case

MESSAGE = (
    "Hello dear, congratulations! Aapka selection ho gaya hai for TechNova Solutions Pvt Ltd. "
    "Registration fee Rs 1,999 turant bhejo UPI hr.technova@okaxis pe. "
    "WhatsApp pe baat karo +91 98765 43210, details https://technova-careers.in/apply"
)
LLM_REPLY = {
    "organizations": [{"value": "TechNova Solutions", "evidence_span": "TechNova Solutions"}],
    "sender_roles": [{"value": "HR recruiter", "evidence_span": "an HR recruiter said so"}],
    "scam_indicators": [
        {"indicator": "payment_request", "evidence_span": "Registration fee Rs 1,999 turant bhejo"},
        {"indicator": "threat", "evidence_span": "your account will be blocked"},
    ],
}


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'a.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


async def _run(engine: Engine, reply: dict[str, object] | None) -> tuple[object, Session]:
    session = Session(engine, expire_on_commit=False)
    request = seed_case(session, [MESSAGE])
    row = EvidenceRepository(session).list_for_case(request.workspace_id, request.case_id)[0]
    evidence = EvidenceItem(
        id=row.id,
        case_id=row.case_id,
        kind="text",
        sha256=row.sha256,
        source_name=row.source_name,
        text=row.content_text,
    )
    llm = fake_llm(reply)
    ctx = AgentContext(session, Provenance(session, request), llm, rules_decisions())
    finding = await TextAgent().run(evidence, ctx)
    session.commit()
    return finding, session


async def test_finding_has_lexical_and_llm_signals_entities_and_stage_hints(
    engine: Engine,
) -> None:
    finding, session = await _run(engine, LLM_REPLY)

    families = {s.family for s in finding.signals}  # type: ignore[attr-defined]
    # The rules decision backend is keyword-based: same "lexical" family as the patterns.
    assert families == {"lexical", "llm"}
    names = {s.name.split(":")[0] for s in finding.signals}  # type: ignore[attr-defined]
    assert names == {"pattern", "decide", "llm"}
    entities = {(e.type, e.value) for e in finding.entities}  # type: ignore[attr-defined]
    assert {
        ("Phone", "+919876543210"),
        ("Account", "hr.technova@okaxis"),
        ("URL", "https://technova-careers.in/apply"),
        ("Domain", "technova-careers.in"),
        ("Transaction", "INR 1999"),
        ("Organization", "technova solutions pvt ltd"),
        ("Organization", "technova solutions"),
    } <= entities
    # Hallucinated spans are dropped: no role entity, no threat signal.
    assert ("Person", "hr recruiter") not in entities
    assert "llm:threat" not in {s.name for s in finding.signals}  # type: ignore[attr-defined]
    stages = {h.stage for h in finding.stage_hints}  # type: ignore[attr-defined]
    assert "S7_FINANCIAL_EXPLOITATION" in stages
    assert all(s.artifact_id for s in finding.signals)  # type: ignore[attr-defined]
    session.close()


async def test_tool_runs_record_decision_and_llm_metadata(engine: Engine) -> None:
    _, session = await _run(engine, LLM_REPLY)

    runs = {r.tool: r for r in session.exec(select(ToolRun))}
    assert set(runs) == {
        "scam_patterns",
        "identifier_extractor",
        "decision_layer",
        "llm_extraction",
    }
    assert all(r.status == "succeeded" for r in runs.values())
    assert runs["decision_layer"].meta_json["backend"] == "rules"
    assert runs["llm_extraction"].meta_json["llm_used"] is True
    assert runs["llm_extraction"].meta_json["model"] == "fake-model"
    spans = {
        a.span_text for a in session.exec(select(Artifact).where(Artifact.kind == "pattern_match"))
    }
    assert "Registration fee" in spans
    session.close()


async def test_offline_llm_is_recorded_and_the_agent_still_works(engine: Engine) -> None:
    finding, session = await _run(engine, None)

    assert {s.family for s in finding.signals} == {"lexical"}  # type: ignore[attr-defined]
    llm_run = session.exec(select(ToolRun).where(ToolRun.tool == "llm_extraction")).one()
    assert llm_run.meta_json["llm_used"] is False
    assert llm_run.meta_json["outcome"] == "disabled"
    session.close()


async def test_the_llm_never_sees_raw_identifiers(engine: Engine) -> None:
    llm_bodies: list[str] = []

    def reply(body: dict[str, object]) -> dict[str, object]:
        llm_bodies.append(json.dumps(body, ensure_ascii=False))
        return LLM_REPLY

    _, session = await _run(engine, reply)  # type: ignore[arg-type]

    assert "98765 43210" not in llm_bodies[0]
    assert "hr.technova@okaxis" not in llm_bodies[0]
    session.close()
