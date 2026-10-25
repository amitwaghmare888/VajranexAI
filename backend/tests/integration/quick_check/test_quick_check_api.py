"""Quick Check over HTTP with the real pipeline (offline): same answer as an investigation of
the same text, nothing stored but an audit entry, watchlist read-only, roles and limits."""

import time
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, SQLModel, func, select

from app.core.normalize import safe_label
from app.repositories.models import AuditLogEntry
from tests.integration.conftest import ApiClient, UserFactory

QUICK_CHECK = "/api/v1/quick-check"
GOLDEN = Path(__file__).parents[2] / "golden"
HINGLISH = (GOLDEN / "fake_job_hinglish" / "message.txt").read_text(encoding="utf-8")
PHISHING = (GOLDEN / "phishing_link_case" / "message.txt").read_text(encoding="utf-8")
SCAM = (
    "Congratulations! Aapka selection ho gaya hai for Globex Infotech Pvt Ltd. "
    "Registration fee Rs 1,999 turant bhejo UPI globex.hr@okaxis pe. Call +91 98765 43210."
)
# Tables an external call or a sign-in may write to; everything else must stay unchanged.
_CALL_TABLES = {"audit_log", "llm_cache", "ti_usage", "refresh_tokens", "alembic_version"}


def _signed_in(api: ApiClient, make_user: UserFactory, role: str = "investigator") -> str:
    workspace_id = make_user(f"{role}@example.com", role).workspace_id  # type: ignore[arg-type]
    api.login(f"{role}@example.com")
    return workspace_id


def _investigate(api: ApiClient, evidence: dict[str, Any]) -> dict[str, Any]:
    case_id = api.post("/api/v1/cases", {"title": "Same text"}).json()["id"]
    if "urls" in evidence:
        assert api.post(f"/api/v1/cases/{case_id}/evidence/urls", evidence).status_code == 201
    else:
        assert api.post(f"/api/v1/cases/{case_id}/evidence", evidence).status_code == 201
    run_id = api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"]
    deadline = time.monotonic() + 30
    while api.get(f"/api/v1/investigations/{run_id}").json()["status"] not in ("succeeded",):
        assert time.monotonic() < deadline, "investigation did not finish"
        time.sleep(0.1)
    report: dict[str, Any] = api.get(f"/api/v1/cases/{case_id}/report").json()
    return report


def _as_quick_check(report: dict[str, Any]) -> dict[str, Any]:
    """The fields a Quick Check shows, taken from a case report (artifact and evidence ids
    differ by construction, so they are left out)."""
    return {
        "risk_level": report["risk_level"],
        "risk_rationale": report["risk_rationale"],
        "current_stage": _stage(report["current_stage"]),
        "predicted_next": report["predicted_next"],
        "claims": [
            {
                "statement": c["statement"],
                "status": c["status"],
                "severity": c["severity"],
                "confidence": c["confidence"],
                "stage": c["stage"],
                "independent_sources": len({s["family"] for s in c["support"]}),
                "support": [
                    {"tool": s["tool"], "family": s["family"], "excerpt": s["excerpt"]}
                    for s in c["support"]
                ],
            }
            for c in report["claims"]
        ],
        "identifiers": [
            {
                "type": i["type"],
                "safe_value": safe_label(
                    i["type"], i["value"] if i["type"] in ("URL", "Domain") else i["label"]
                ),
                "threat_intel": i["threat_intel"],
                "other_case_count": len(i["other_case_ids"]),
            }
            for i in report["identifiers"]
        ],
        "recommended_actions": report["recommended_actions"],
        "limitations": report["limitations"],
    }


def _stage(stage: dict[str, Any] | None) -> dict[str, Any] | None:
    return stage and {key: stage[key] for key in ("id", "name", "confidence")}


def _shown(result: dict[str, Any]) -> dict[str, Any]:
    """The same fields from a Quick Check result."""
    fields = {key: result[key] for key in _as_quick_check(_EMPTY_REPORT)}
    return fields | {"current_stage": _stage(result["current_stage"])}


_EMPTY_REPORT: dict[str, Any] = {
    "risk_level": None,
    "risk_rationale": [],
    "current_stage": None,
    "predicted_next": [],
    "claims": [],
    "identifiers": [],
    "recommended_actions": [],
    "limitations": [],
}


def _row_counts(db: Session) -> dict[str, int]:
    db.expire_all()
    return {
        table.name: db.exec(select(func.count()).select_from(table)).one()  # type: ignore[call-overload]
        for table in SQLModel.metadata.sorted_tables
        if table.name not in _CALL_TABLES
    }


@pytest.mark.parametrize(
    ("text", "evidence"),
    [
        (HINGLISH, {"text": HINGLISH}),
        (PHISHING, {"text": PHISHING}),
        ("hxxp://sbi-kyc-update[.]in/login", {"urls": ["hxxp://sbi-kyc-update[.]in/login"]}),
    ],
    ids=["hinglish-job", "phishing-message", "single-url"],
)
def test_quick_check_matches_an_investigation_of_the_same_text(
    api: ApiClient, make_user: UserFactory, text: str, evidence: dict[str, Any]
) -> None:
    _signed_in(api, make_user)
    checked = api.post(QUICK_CHECK, {"text": text})
    assert checked.status_code == 200, checked.text

    report = _investigate(api, evidence)

    result = checked.json()
    assert result["input_kind"] == ("url" if "urls" in evidence else "text")
    assert result["identifiers"], "the comparison needs something to compare"
    assert _shown(result) == _as_quick_check(report)
    assert len(result["predicted_next"]) == 2


def test_nothing_is_stored_but_an_audit_entry_without_the_text(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    _signed_in(api, make_user)
    before = _row_counts(db)

    result = api.post(QUICK_CHECK, {"text": SCAM})

    assert result.status_code == 200
    assert result.headers["Cache-Control"] == "no-store"
    assert _row_counts(db) == before
    entry = db.exec(select(AuditLogEntry).where(AuditLogEntry.action == "quick_check")).one()
    assert entry.target_type == "quick_check"
    assert entry.detail_json == {"input": "text", "risk_level": result.json()["risk_level"]}
    stored = str(entry.model_dump())
    for fragment in ("globex", "98765", "1,999", "Congratulations"):
        assert fragment not in stored.lower()
    assert api.get("/api/v1/cases").json()["items"] == []


def test_reuse_and_the_watchlist_are_read_but_never_written(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    _signed_in(api, make_user)
    _investigate(api, {"text": SCAM})
    entry = {"type": "Account", "value": "globex.hr@okaxis", "status": "malicious", "note": ""}
    assert api.post("/api/v1/watchlist", entry).status_code == 201
    before = _row_counts(db)

    result = api.post(QUICK_CHECK, {"text": f"Pay the fee to globex.hr@okaxis. {SCAM}"}).json()

    assert result["watchlist_matches"] == [
        {"type": "Account", "safe_value": "globex.hr@okaxis", "status": "malicious"}
    ]
    assert "Account globex.hr@okaxis is on the watchlist as malicious" in [
        c["statement"] for c in result["claims"]
    ]
    phone = next(i for i in result["identifiers"] if i["type"] == "Phone")
    assert phone == {
        "type": "Phone",
        "safe_value": "+91 98••• ••210",
        "threat_intel": {},
        "other_case_count": 1,
    }
    assert _row_counts(db) == before  # no match row, notification, claim or graph row
    assert api.get("/api/v1/notifications").json()["unread"] == 0


def test_a_viewer_can_check_and_links_are_defanged(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user, "viewer")

    result = api.post(QUICK_CHECK, {"text": "  https://sbi-kyc-update.in/login  "})

    assert result.status_code == 200
    body = result.json()
    assert body["input_kind"] == "url"
    urls = [i["safe_value"] for i in body["identifiers"] if i["type"] == "URL"]
    assert urls == ["hxxps://sbi-kyc-update[.]in/login"]


def test_offline_mode_is_respected(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user, "admin")
    assert api.put("/api/v1/workspace/offline-mode", {"enabled": True}).status_code == 200

    result = api.post(QUICK_CHECK, {"text": SCAM}).json()

    assert any("Offline mode was on" in note for note in result["limitations"])


def test_blank_and_oversized_input_is_refused(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user)

    blank = api.post(QUICK_CHECK, {"text": "   "})
    long = api.post(QUICK_CHECK, {"text": "a" * 4001})
    unbounded = api.post(QUICK_CHECK, {"text": "a" * 20_001})

    assert (blank.status_code, blank.json()["detail"]) == (
        422,
        "Paste a message or a link to check.",
    )
    assert long.status_code == 422
    assert "up to 4,000 characters" in long.json()["detail"]
    assert unbounded.status_code == 422


def test_quick_check_requires_a_session(api: ApiClient) -> None:
    assert api.post(QUICK_CHECK, {"text": SCAM}).status_code == 401
