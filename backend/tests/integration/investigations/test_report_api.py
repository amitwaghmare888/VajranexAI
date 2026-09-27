"""Whole slice over HTTP with the real pipeline (offline): run, report, case summary."""

import json
import time
from typing import Any

from tests.integration.conftest import ApiClient, UserFactory

SCAM = (
    "Congratulations! Aapka selection ho gaya hai for Globex Infotech Pvt Ltd. "
    "Registration fee Rs 1,999 turant bhejo UPI globex.hr@okaxis pe. Call +91 98765 43210."
)


def _finished(api: ApiClient, run_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        run: dict[str, Any] = api.get(f"/api/v1/investigations/{run_id}").json()
        if run["status"] in ("succeeded", "failed"):
            return run
        time.sleep(0.1)
    raise AssertionError("investigation did not finish")


def test_investigation_produces_a_report_and_updates_the_case(
    api: ApiClient, make_user: UserFactory
) -> None:
    make_user("asha@example.com")
    api.login("asha@example.com")
    case_id = api.post("/api/v1/cases", {"title": "Globex job offer"}).json()["id"]
    api.post(f"/api/v1/cases/{case_id}/evidence", {"text": SCAM})
    assert api.get(f"/api/v1/cases/{case_id}/report").status_code == 404

    run = _finished(api, api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"])

    assert run["status"] == "succeeded", run["error"]
    report = api.get(f"/api/v1/cases/{case_id}/report").json()
    assert report["risk_level"] == "HIGH"  # keyword evidence only: INFERRED claims
    assert report["narrative_source"] == "template"
    assert any(c["statement"] == "Message requests a payment or fee" for c in report["claims"])
    assert all(c["support"] for c in report["claims"])
    assert {i["value"] for i in report["identifiers"]} >= {"+919876543210", "globex.hr@okaxis"}
    assert any("offline mode" in note for note in report["limitations"])
    case = api.get(f"/api/v1/cases/{case_id}").json()
    assert case["risk_level"] == "HIGH"
    assert case["current_stage"] == report["current_stage"]["id"]
    assert [p["stage"] for p in case["predicted_next"]] == [
        p["id"] for p in report["predicted_next"]
    ]
    nodes = [(e["node"], e["status"]) for e in _events(api, run["id"])]
    assert ("build_report", "succeeded") in nodes
    assert len(api.get(f"/api/v1/cases/{case_id}/graph").json()["nodes"]) > 3


def _events(api: ApiClient, run_id: str) -> list[dict[str, Any]]:
    with api.http.stream("GET", f"/api/v1/investigations/{run_id}/events") as response:
        body = "".join(response.iter_text())
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]
