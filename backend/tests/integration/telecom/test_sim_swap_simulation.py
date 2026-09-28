"""Simulated SIM swap events over HTTP: labelled, audited, on the timeline, through a run."""

import time
from typing import Any

from sqlmodel import Session, select

from app.agents.telecom_agent import SIMULATED_NOTE
from app.repositories.models import AuditLogEntry, Evidence
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.evidence.test_upload_api import _case


def _simulate(api: ApiClient, case_id: str, phone: str = "+91 98123 45678") -> Any:
    return api.post(f"/api/v1/cases/{case_id}/evidence/telecom-simulation", {"phone": phone})


def _wait(api: ApiClient, run_id: str) -> dict[str, Any]:
    for _ in range(200):
        run: dict[str, Any] = api.get(f"/api/v1/investigations/{run_id}").json()
        if run["status"] in ("succeeded", "failed"):
            return run
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_simulated_events_are_labelled_and_audited(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case(api, make_user)

    response = _simulate(api, case_id)

    assert response.status_code == 201
    items = response.json()
    assert [i["source_name"] for i in items] == [
        "Simulated: SIM serial changed",
        "Simulated: New device fingerprint",
        "Simulated: Location jumped over 100 km",
        "Simulated: OTPs requested within 5 minutes of a SIM change",
    ]
    assert all(i["kind"] == "telecom_event" and i["simulated"] for i in items)
    row = db.get(Evidence, items[0]["id"])
    assert row is not None
    assert row.content_text is not None
    assert '"phone": "+919812345678"' in row.content_text  # the hashed record
    audits = db.exec(select(AuditLogEntry).where(AuditLogEntry.target_id == items[0]["id"])).all()
    assert [(a.action, a.detail_json["simulated"]) for a in audits] == [("create", True)]
    timeline = api.get(f"/api/v1/cases/{case_id}/timeline").json()
    assert [t["simulated"] for t in timeline] == [True] * 4
    assert timeline[0]["excerpt"].startswith("SIM serial changed from 8991")
    assert [h["stage"] for h in timeline[3]["stage_hints"]] == ["S6_ACCOUNT_TAKEOVER"]


def test_only_editors_simulate_and_the_number_must_be_valid(
    api: ApiClient, make_user: UserFactory
) -> None:
    case_id = _case(api, make_user)
    bad_number = _simulate(api, case_id, "12345678")
    viewer = make_user("vik@example.com", role="viewer")
    api.login(viewer.email)

    assert bad_number.status_code == 422
    assert _simulate(api, case_id).status_code == 403


def test_a_run_infers_a_sim_swap_and_says_the_events_are_simulated(
    api: ApiClient, make_user: UserFactory
) -> None:
    case_id = _case(api, make_user)
    _simulate(api, case_id)

    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()

    assert _wait(api, run["id"])["status"] == "succeeded"
    report = api.get(f"/api/v1/cases/{case_id}/report").json()
    [claim] = [c for c in report["claims"] if c["statement"].startswith("Possible SIM swap")]
    assert (claim["status"], claim["confidence"]) == ("INFERRED", 0.8)  # one family
    assert {s["family"] for s in claim["support"]} == {"telecom"}
    # One family: the INFERRED claim scores 0.6 x 0.80 = 0.48 for S6, under the 0.5 needed to
    # count as reached, so simulated events alone never mark the takeover as happened.
    [s6] = [s for s in report["stages"] if s["id"] == "S6_ACCOUNT_TAKEOVER"]
    assert (s6["confidence"], s6["reached"]) == (0.48, False)
    assert SIMULATED_NOTE in report["limitations"]
