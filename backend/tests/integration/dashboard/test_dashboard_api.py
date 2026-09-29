"""Dashboard summary: KPIs with period start values, stages, reused identifiers, recent cases,
running investigations, workspace isolation."""

import asyncio
from typing import Any

from fastapi import FastAPI
from sqlmodel import Session

from app.orchestrator.contracts import RunRequest
from app.repositories.investigations import InvestigationRepository
from app.services.dashboard_service import SummaryCache
from tests.conftest import FakeClock
from tests.helpers import seed_case
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

# Synthetic messages sharing one fake phone number.
FEE = (
    "Congratulations! You are selected. Pay a registration fee of Rs 1999 to UPI "
    "hr.globex@ybl within 24 hours. Contact HR on WhatsApp +91 98765 43210."
)
FOLLOW_UP = "Salary ke liye call karo +91 98765 43210, part-time job confirm hai."
# An independent LLM span, so the payment request is CONFIRMED (lexical + llm).
LLM_REPLY = {
    "organizations": [],
    "sender_roles": [],
    "scam_indicators": [
        {"indicator": "payment_request", "evidence_span": "registration fee of Rs 1999"}
    ],
}


def _investigated(
    db: Session, workspace_id: str, text: str, title: str, llm: dict[str, Any] | None = None
) -> RunRequest:
    request = seed_case(db, [text], workspace_id=workspace_id, title=title)
    report = asyncio.run(run_pipeline(db, request, llm))
    repo = InvestigationRepository(db)
    run = repo.get_any(request.run_id)
    assert run is not None
    repo.set_status(run, "succeeded", report=report)
    db.commit()
    return request


def _pair(kpi: dict[str, Any]) -> tuple[int, int]:
    return kpi["value"], kpi["previous"]


def test_summary_of_an_empty_workspace(api: ApiClient, make_user: UserFactory) -> None:
    make_user("asha@example.com")
    api.login("asha@example.com")

    body = api.get("/api/v1/dashboard/summary").json()

    assert body["period_days"] == 30
    assert body["open_cases"] == {"value": 0, "previous": 0, "delta": 0, "series": [0] * 30}
    assert body["total_cases"] == 0
    assert body["cases_per_stage"] == {}
    assert body["reused_identifiers"] == body["recent_cases"] == body["running"] == []


def test_summary_counts_the_workspace_and_compares_with_the_period_start(
    api: ApiClient, make_user: UserFactory, db: Session, app: FastAPI, clock: FakeClock
) -> None:
    app.state.dashboard_cache = SummaryCache(ttl_seconds=0)
    user = make_user("asha@example.com")
    api.login("asha@example.com")
    first = _investigated(db, user.workspace_id, FEE, "Fee request", LLM_REPLY)
    _investigated(db, user.workspace_id, FOLLOW_UP, "Follow-up call")
    waiting = seed_case(db, ["Pay now"], workspace_id=user.workspace_id, title="Queued")
    other = make_user("ravi@example.com")
    _investigated(db, other.workspace_id, FEE, "Other workspace")
    # Rows are stamped with the real time, after the fake clock was frozen; KPIs count "as of now".
    # Seeding three investigated cases can take more than a second on a slow machine.
    clock.advance(minutes=1)

    body = api.get("/api/v1/dashboard/summary").json()

    assert body["total_cases"] == 3
    # Everything was created inside the period, so every value started at zero.
    assert _pair(body["open_cases"]) == (3, 0)
    assert _pair(body["high_risk_cases"]) == (1, 0)
    assert body["confirmed_claims"]["value"] >= 1
    assert body["confirmed_claims"]["previous"] == 0
    assert _pair(body["cross_case_links"]) == (1, 0)
    assert body["cases_per_stage"]["S7_FINANCIAL_EXPLOITATION"] == 1
    [reused] = body["reused_identifiers"]
    assert reused["type"] == "Phone"
    assert reused["safe_value"] == "+91 98••• ••210"
    assert reused["case_count"] == 2
    recent = {c["id"]: c for c in body["recent_cases"]}
    assert recent[first.case_id]["reference"].startswith("VX-")
    assert recent[first.case_id]["evidence_count"] == 1
    assert recent[first.case_id]["risk_level"] == "CRITICAL"
    assert [r["run_id"] for r in body["running"]] == [waiting.run_id]

    clock.advance(days=31)
    api.login("asha@example.com")  # the session expired meanwhile
    later = api.get("/api/v1/dashboard/summary").json()

    # Seen from 31 days on, the same cases existed at the period start.
    assert _pair(later["open_cases"]) == (3, 3)
    assert _pair(later["high_risk_cases"]) == (1, 1)
    assert later["confirmed_claims"]["previous"] == later["confirmed_claims"]["value"]
    assert _pair(later["cross_case_links"]) == (1, 1)


def test_summary_needs_a_session(api: ApiClient) -> None:
    assert api.get("/api/v1/dashboard/summary").status_code == 401
