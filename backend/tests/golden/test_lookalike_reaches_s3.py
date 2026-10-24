"""QA-29: the SBI KYC SMS with a look-alike bank link reaches S3 (phishing delivery) when threat
intelligence cannot answer, either unreachable (keys set, every call fails) or switched off. The
look-alike link is local evidence of phishing delivery; it does not need a feed to say so."""

from pathlib import Path

import httpx2
import pytest
from pydantic import SecretStr
from sqlmodel import Session, SQLModel

from app.core.config import Settings
from app.infra.database import create_db_engine
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.build import PipelineDeps, build_pipeline
from app.repositories.claims import ClaimRepository
from tests.helpers import fake_llm, noop_emit, rules_decisions, seed_case

MESSAGE = (Path(__file__).with_name("phishing_link_case") / "message.txt").read_text("utf-8")


def _unreachable(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("unreachable", request=request)


@pytest.mark.parametrize("condition", ["unreachable", "off"])
async def test_lookalike_link_reaches_phishing_delivery_without_threat_intel(
    tmp_path: Path, condition: str
) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'qa29.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    settings = Settings(
        _env_file=None,
        secret_key_file=tmp_path / "k",
        jwt_secret=SecretStr("x" * 40),
        threat_intel_enabled=condition == "unreachable",
        use_fixtures=False,
        virustotal_api_key=SecretStr("k"),
        google_safe_browsing_api_key=SecretStr("k"),
        urlhaus_auth_key=SecretStr("k"),
        ipqs_api_key=SecretStr("k"),
    )
    ti = ThreatIntelService(settings, engine, transport=httpx2.MockTransport(_unreachable))
    deps = PipelineDeps(
        settings=settings, llm=fake_llm(None), decisions=rules_decisions(), threat_intel=ti
    )
    with Session(engine) as session:
        request = seed_case(session, [MESSAGE], title="QA-29")
        report = await build_pipeline(deps, node_timeout_seconds=30).run(
            session, request, noop_emit
        )  # type: ignore[arg-type]
        claims = {
            c.template_id: c.status
            for c in ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
        }
    await ti.aclose()
    engine.dispose()

    assert "malicious_link" not in claims  # no feed answered
    assert claims["brand_lookalike"] == "CONFIRMED"
    assert report["reached_stages"] == [
        "S3_PHISHING_DELIVERY",
        "S4_CREDENTIAL_HARVEST",
        "S5_IMPERSONATION",
    ]
    assert report["current_stage"]["id"] == "S5_IMPERSONATION"
    assert "S3_PHISHING_DELIVERY" not in [p["id"] for p in report["predicted_next"]]
