"""Claims tab API: corroboration chains over a real offline run, and audited feedback."""

import time
from typing import Any

from sqlmodel import Session, select

from app.repositories.models import AuditLogEntry, ClaimFeedback
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.evidence.test_upload_api import _case

SCAM = (
    "Congratulations! Aapka selection ho gaya hai for Globex Infotech Pvt Ltd. "
    "Registration fee Rs 1,999 turant bhejo UPI globex.hr@okaxis pe. Call +91 98765 43210."
)


def _investigated_case(api: ApiClient, make_user: UserFactory) -> str:
    case_id = _case(api, make_user)
    api.post(f"/api/v1/cases/{case_id}/evidence", {"text": SCAM})
    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()
    for _ in range(200):
        if api.get(f"/api/v1/investigations/{run['id']}").json()["status"] == "succeeded":
            return case_id
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def _claims(api: ApiClient, case_id: str) -> list[dict[str, Any]]:
    response = api.get(f"/api/v1/cases/{case_id}/claims")
    assert response.status_code == 200
    claims: list[dict[str, Any]] = response.json()
    return claims


def test_each_claim_carries_its_corroboration_chain(api: ApiClient, make_user: UserFactory) -> None:
    case_id = _investigated_case(api, make_user)
    evidence = api.get(f"/api/v1/cases/{case_id}/evidence").json()[0]

    claims = _claims(api, case_id)

    by_template = {c["template_id"]: c for c in claims}
    payment = by_template["payment_request"]
    assert (payment["status"], payment["confidence"], payment["mitre_ids"]) == (
        "INFERRED", 0.9, ["T1657"]
    )  # fmt: skip
    assert payment["families"] == 1
    assert payment["feedback"] is None
    [first, *_] = payment["chain"]
    assert (first["source"], first["tool"], first["family"]) == (
        "Pattern rules", "scam_patterns", "lexical"
    )  # fmt: skip
    assert first["evidence_sha256"] == evidence["sha256"]
    assert first["artifact_id"]
    assert first["ran_at"].endswith("Z")
    excerpt = first["excerpt"]
    highlighted = excerpt["text"][excerpt["highlight_start"] : excerpt["highlight_end"]]
    assert highlighted.lower() in SCAM.lower()
    assert [c["confidence"] for c in claims] == sorted(
        (c["confidence"] for c in claims), reverse=True
    )


def test_feedback_is_stored_with_the_user_and_audited(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _investigated_case(api, make_user)
    claim_id = _claims(api, case_id)[0]["id"]

    given = api.post(f"/api/v1/claims/{claim_id}/feedback", {"verdict": "rejected"})
    again = api.post(f"/api/v1/claims/{claim_id}/feedback", {"verdict": "confirmed"})

    assert given.status_code == 200
    assert (again.json()["verdict"], again.json()["user_name"]) == ("confirmed", "asha")
    shown = next(c for c in _claims(api, case_id) if c["id"] == claim_id)
    assert shown["feedback"]["verdict"] == "confirmed"  # the newest
    rows = db.exec(select(ClaimFeedback).where(ClaimFeedback.claim_id == claim_id)).all()
    assert sorted(r.verdict for r in rows) == ["confirmed", "rejected"]  # history kept
    audits = db.exec(select(AuditLogEntry).where(AuditLogEntry.target_id == claim_id)).all()
    assert [a.detail_json for a in audits] == [{"feedback": "rejected"}, {"feedback": "confirmed"}]
    assert shown["status"] in ("CONFIRMED", "INFERRED", "CONTEXT")  # feedback never changes it


def test_viewers_cannot_give_feedback_and_other_workspaces_see_nothing(
    api: ApiClient, make_user: UserFactory
) -> None:
    case_id = _investigated_case(api, make_user)
    claim_id = _claims(api, case_id)[0]["id"]
    viewer = make_user("vik@example.com", role="viewer")
    api.login(viewer.email)
    assert (
        api.post(f"/api/v1/claims/{claim_id}/feedback", {"verdict": "confirmed"}).status_code == 403
    )
    make_user("ravi@example.com")
    api.login("ravi@example.com")

    assert api.get(f"/api/v1/cases/{case_id}/claims").status_code == 404
    assert (
        api.post(f"/api/v1/claims/{claim_id}/feedback", {"verdict": "confirmed"}).status_code == 404
    )


def test_no_claims_before_the_first_run(api: ApiClient, make_user: UserFactory) -> None:
    case_id = _case(api, make_user)

    assert _claims(api, case_id) == []
