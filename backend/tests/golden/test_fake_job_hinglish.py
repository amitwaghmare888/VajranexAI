"""Golden case: the whole pipeline on a synthetic Hinglish fake job offer (offline, rules)."""

import json
import time
from pathlib import Path
from typing import Any

from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from app.repositories.claims import ClaimRepository
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

CASE_DIR = Path(__file__).with_name("fake_job_hinglish")
MESSAGE = (CASE_DIR / "message.txt").read_text(encoding="utf-8")
EXPECTED: dict[str, Any] = json.loads((CASE_DIR / "expected.json").read_text(encoding="utf-8"))
# reliability-jobs skill: golden case end to end under 45 s with fixtures.
MAX_SECONDS = 45


async def test_golden_fake_job_hinglish(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'golden.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        prior = seed_case(session, [EXPECTED["prior_case_message"]], title="Earlier case")
        await run_pipeline(session, prior)
        request = seed_case(session, [MESSAGE], workspace_id=prior.workspace_id, title="Golden")
        started = time.perf_counter()
        report = await run_pipeline(session, request)
        elapsed = time.perf_counter() - started
        claims = {
            c.template_id: c
            for c in ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
        }
    engine.dispose()

    identifiers = {(i["type"], i["value"]) for i in report["identifiers"]}
    entity_types = set(report["entities_summary"])
    for kind, value in EXPECTED["entities"]:
        assert (kind, value) in identifiers or (kind == "Organization" and kind in entity_types)
    assert {tid: claims[tid].status for tid in EXPECTED["claims"]} == EXPECTED["claims"]
    confidences = EXPECTED["claim_confidences"]
    assert {tid: claims[tid].confidence for tid in confidences} == confidences
    assert not set(EXPECTED["absent_claims"]) & set(claims)
    assert report["current_stage"]["id"] == EXPECTED["current_stage"]
    assert report["reached_stages"] == EXPECTED["reached_stages"]
    top2 = [p["id"] for p in report["predicted_next"]]
    assert len(top2) == 2
    assert EXPECTED["top2_contains"] in top2
    assert report["risk_level"] == EXPECTED["risk_level"]
    assert elapsed < MAX_SECONDS
