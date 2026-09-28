"""The assembled pipeline on a real database: claims with support, idempotent re-runs."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, func, select

from app.agents.url_agent import TI_OFF
from app.core.config import Settings
from app.infra.database import create_db_engine
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.build import PipelineDeps, build_pipeline
from app.orchestrator.contracts import RunRequest
from app.orchestrator.pipeline import OFFLINE_LIMITATION
from app.repositories.claims import ClaimRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import ClaimSupport, KgEdge, KgNode, ToolRun, Workspace
from tests.helpers import fake_llm, noop_emit, rules_decisions, seed_case

SCAM = (
    "Congratulations! Aapka selection ho gaya hai for Globex Infotech Pvt Ltd. "
    "Registration fee Rs 1,999 turant bhejo UPI globex.hr@okaxis pe. "
    "Call +91 98765 43210."
)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'run.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


async def run_pipeline(
    session: Session, request: RunRequest, llm_reply: dict[str, Any] | None = None
) -> dict[str, Any]:
    settings = Settings(_env_file=None, secret_key_file=Path("unused"), jwt_secret="x" * 40)
    deps = PipelineDeps(settings=settings, llm=fake_llm(llm_reply), decisions=rules_decisions())
    pipeline = build_pipeline(deps, node_timeout_seconds=30)
    return await pipeline.run(session, request, noop_emit)  # type: ignore[arg-type]


def _new_run(session: Session, request: RunRequest) -> RunRequest:
    run = InvestigationRepository(session).create(
        workspace_id=request.workspace_id, case_id=request.case_id, requested_by=None
    )
    session.commit()
    return RunRequest(request.workspace_id, request.case_id, run.id)


async def _claims(
    engine: Engine, llm_reply: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    with Session(engine) as session:
        request = seed_case(session, [SCAM])
        report = await run_pipeline(session, request, llm_reply)
        claims = ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
        for claim in claims:
            supports = ClaimRepository(session).supports_for(request.workspace_id, claim.id)
            assert supports, claim.statement
        return {c.template_id: c for c in claims}, report


async def test_keyword_evidence_alone_is_inferred_and_every_claim_has_support(
    engine: Engine,
) -> None:
    by_template, report = await _claims(engine)

    # Patterns and the rules decision backend are one lexical family: no confirmation.
    payment = by_template["payment_request"]
    assert (payment.status, payment.confidence) == ("INFERRED", 0.9)
    assert by_template["coordinated_scam_indicators"].status == "INFERRED"
    assert by_template["organization_named"].status == "CONTEXT"
    assert any("one lexical source" in item for item in report["limitations"])


async def test_an_independent_llm_span_confirms_the_payment_request(engine: Engine) -> None:
    reply = {
        "organizations": [],
        "sender_roles": [],
        "scam_indicators": [
            {"indicator": "payment_request", "evidence_span": "Registration fee Rs 1,999"}
        ],
    }

    by_template, _ = await _claims(engine, reply)

    payment = by_template["payment_request"]
    # lexical 0.90 and llm 0.70: 1 - 0.10 * 0.30 = 0.97.
    assert (payment.status, payment.confidence, payment.severity) == ("CONFIRMED", 0.97, "CRITICAL")


async def test_rerun_keeps_the_graph_and_gives_the_new_run_its_own_claims(engine: Engine) -> None:
    with Session(engine) as session:
        first = seed_case(session, [SCAM])
        await run_pipeline(session, first)
        nodes = session.exec(select(func.count()).select_from(KgNode)).one()
        edges = session.exec(select(func.count()).select_from(KgEdge)).one()
        second = _new_run(session, first)
        await run_pipeline(session, second)

        assert session.exec(select(func.count()).select_from(KgNode)).one() == nodes
        assert session.exec(select(func.count()).select_from(KgEdge)).one() == edges
        repo = ClaimRepository(session)
        first_claims = repo.list_for_run(first.workspace_id, first.run_id)
        second_claims = repo.list_for_run(second.workspace_id, second.run_id)
        # Claims of equal confidence are ordered by random id, so compare as sorted lists.
        assert sorted(c.statement for c in first_claims) == sorted(
            c.statement for c in second_claims
        )
        assert session.exec(select(func.count()).select_from(ClaimSupport)).one() > 0


async def test_identifier_reused_in_another_case_becomes_an_inferred_claim(engine: Engine) -> None:
    with Session(engine) as session:
        earlier = seed_case(session, ["Pay on UPI globex.hr@okaxis"])
        await run_pipeline(session, earlier)
        later = seed_case(session, [SCAM], workspace_id=earlier.workspace_id)
        await run_pipeline(session, later)
        claims = ClaimRepository(session).list_for_run(later.workspace_id, later.run_id)

    reuse = [c for c in claims if c.template_id == "identifier_reuse"]
    # The shared organisation name ("Globex Infotech Pvt Ltd") is not an identifier.
    assert [(c.statement, c.status, c.confidence) for c in reuse] == [
        ("Account globex.hr@okaxis also appears in 1 other case(s)", "INFERRED", 0.6)
    ]


async def test_the_llm_narrative_is_a_follow_up_after_the_template_report(engine: Engine) -> None:
    def reply(body: dict[str, Any]) -> dict[str, Any]:
        if body["model"] == "vx-narrate":
            return {"summary": "The message requests a registration fee; risk is high."}
        return {"organizations": [], "sender_roles": [], "scam_indicators": []}

    settings = Settings(_env_file=None, secret_key_file=Path("unused"), jwt_secret="x" * 40)
    deps = PipelineDeps(settings=settings, llm=fake_llm(reply), decisions=rules_decisions())
    pipeline = build_pipeline(deps, node_timeout_seconds=30)
    with Session(engine) as session:
        request = seed_case(session, [SCAM])
        report = await pipeline.run(session, request, noop_emit)  # type: ignore[arg-type]
        follow_up = pipeline.follow_up(report)
        assert follow_up is not None
        narrated, message = await follow_up(session, request)
        session.commit()
        writer = session.exec(select(ToolRun).where(ToolRun.tool == "narrative_writer")).one()

    # The run itself ends with the deterministic template; the LLM text arrives afterwards.
    assert (report["narrative_source"], report["narrative_pending"]) == ("template", True)
    assert narrated["narrative"] == "The message requests a registration fee; risk is high."
    assert (narrated["narrative_source"], narrated["narrative_pending"]) == ("llm", False)
    assert narrated["claims"] == report["claims"]
    assert message == "Narrative written by fake-model"
    assert writer.status == "succeeded"


async def test_offline_there_is_no_narrative_follow_up(engine: Engine) -> None:
    with Session(engine) as session:
        report = await run_pipeline(session, seed_case(session, [SCAM]))

    assert report["narrative_pending"] is False


async def test_links_found_in_text_are_checked_once_each(engine: Engine) -> None:
    link = "Update KYC at http://sbi-kyc-update.in/login today."
    with Session(engine) as session:
        request = seed_case(session, [link, "Reminder: " + link])
        report = await run_pipeline(session, request)
        runs = session.exec(select(ToolRun).where(ToolRun.tool == "url_heuristics")).all()

    assert [run.evidence_id for run in runs] == [runs[0].evidence_id]
    assert report["limitations"].count(TI_OFF) == 1


async def test_a_known_phishing_link_imitating_the_bank_the_message_names(
    engine: Engine, tmp_path: Path
) -> None:
    settings = Settings(
        _env_file=None,
        secret_key_file=tmp_path / "k",
        jwt_secret="x" * 40,
        threat_intel_enabled=True,
        use_fixtures=True,
    )
    ti = ThreatIntelService(settings, engine)
    text = "Dear SBI customer, your account is blocked. Update KYC: http://sbi-kyc-update.in/login"
    with Session(engine) as session:
        request = seed_case(session, [text])
        deps = PipelineDeps(
            settings=settings, llm=fake_llm(None), decisions=rules_decisions(), threat_intel=ti
        )
        report = await build_pipeline(deps, node_timeout_seconds=30).run(
            session, request, noop_emit
        )  # type: ignore[arg-type]
        repo = ClaimRepository(session)
        claims = {c.template_id: c for c in repo.list_for_run(request.workspace_id, request.run_id)}
        families = {
            tid: {s.family for s in repo.supports_for(request.workspace_id, claims[tid].id)}
            for tid in ("malicious_link", "brand_lookalike")
        }
    await ti.aclose()

    link = claims["malicious_link"]
    assert (link.status, link.confidence, link.severity) == ("CONFIRMED", 0.97, "CRITICAL")
    assert link.statement.endswith("hxxp://sbi-kyc-update[.]in/login")
    assert families["malicious_link"] == {
        "virustotal", "safe_browsing", "urlhaus", "ipqs_url", "url_heuristic"
    }  # fmt: skip
    impersonation = claims["brand_lookalike"]
    assert (impersonation.status, impersonation.confidence) == ("CONFIRMED", 0.88)
    assert impersonation.stage_id == "S5_IMPERSONATION"
    assert families["brand_lookalike"] == {"url_heuristic", "lexical"}
    assert claims["organization_named"].statement == "Message names the organisation SBI"
    [link_id] = [i for i in report["identifiers"] if i["type"] == "URL"]
    assert link_id["threat_intel"] == {
        "VirusTotal": "malicious",
        "Google Safe Browsing": "malicious",
        "URLhaus": "malicious",
        "IPQualityScore URL": "malicious",
    }


async def test_workspace_offline_mode_makes_no_external_call(
    engine: Engine, tmp_path: Path
) -> None:
    settings = Settings(
        _env_file=None,
        secret_key_file=tmp_path / "k",
        jwt_secret="x" * 40,
        threat_intel_enabled=True,
        use_fixtures=True,
    )
    ti = ThreatIntelService(settings, engine)
    llm = fake_llm({"organizations": [], "roles": [], "indicators": []})
    with Session(engine) as session:
        request = seed_case(
            session, ["Dear SBI customer, update KYC: http://sbi-kyc-update.in/login"]
        )
        workspace = session.get(Workspace, request.workspace_id)
        assert workspace is not None
        workspace.offline_mode = True
        session.commit()
        deps = PipelineDeps(
            settings=settings, llm=llm, decisions=rules_decisions(), threat_intel=ti
        )
        report = await build_pipeline(deps, node_timeout_seconds=30).run(
            session, request, noop_emit
        )  # type: ignore[arg-type]
        repo = ClaimRepository(session)
        templates = {c.template_id for c in repo.list_for_run(request.workspace_id, request.run_id)}
    await ti.aclose()

    assert llm.requests == []  # type: ignore[attr-defined]
    assert report["narrative_pending"] is False
    assert OFFLINE_LIMITATION in report["limitations"]
    assert TI_OFF in report["limitations"]
    assert "malicious_link" not in templates  # no verdicts offline
    assert "brand_lookalike" in templates  # local heuristics still work
