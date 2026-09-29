"""Case intake API: create, list, get, pasted evidence, roles, CSRF, workspace isolation, audit."""

import hashlib
from datetime import UTC, datetime

from sqlmodel import Session, select

from app.repositories.cases import CaseRepository
from app.repositories.models import AuditLogEntry, Case, Evidence
from tests.integration.conftest import ApiClient, UserFactory

MESSAGE = "Aapka KYC pending hai. Turant 9876543210 par call karo."


def _signed_in(api: ApiClient, make_user: UserFactory, email: str = "asha@example.com") -> str:
    user = make_user(email)
    api.login(email)
    return user.workspace_id


def test_create_get_and_list_cases_newest_first_with_paging(
    api: ApiClient, make_user: UserFactory
) -> None:
    _signed_in(api, make_user)
    ids = [
        api.post("/api/v1/cases", {"title": f"  Case {i}  ", "description": " "}).json()["id"]
        for i in range(3)
    ]

    one = api.get(f"/api/v1/cases/{ids[0]}").json()
    first = api.get("/api/v1/cases?limit=2").json()
    second = api.get(f"/api/v1/cases?limit=2&cursor={first['next_cursor']}").json()

    assert one["title"] == "Case 0"
    assert one["description"] is None
    assert one["evidence_count"] == 0
    assert one["risk_level"] is None
    assert one["predicted_next"] == []
    assert [c["id"] for c in first["items"] + second["items"]] == ids[::-1]
    assert second["next_cursor"] is None


def test_pasted_evidence_is_hashed_counted_and_audited(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    _signed_in(api, make_user)
    case_id = api.post("/api/v1/cases", {"title": "KYC scam"}).json()["id"]

    created = api.post(f"/api/v1/cases/{case_id}/evidence", {"text": MESSAGE, "kind": "chat"})

    assert created.status_code == 201
    body = created.json()
    raw = MESSAGE.encode()
    assert body["sha256"] == hashlib.sha256(raw).hexdigest()
    assert body["size_bytes"] == len(raw)
    assert body["kind"] == "chat"
    assert body["source_name"] == "Pasted text"
    assert "text" not in body
    assert api.get(f"/api/v1/cases/{case_id}").json()["evidence_count"] == 1
    assert [e["id"] for e in api.get(f"/api/v1/cases/{case_id}/evidence").json()] == [body["id"]]
    stored = db.get(Evidence, body["id"])
    assert stored is not None
    assert stored.content_text == MESSAGE
    audited = db.exec(select(AuditLogEntry).where(AuditLogEntry.action == "create")).all()
    assert sorted(e.target_type for e in audited) == ["case", "evidence"]


def test_blank_or_oversized_evidence_is_rejected(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user)
    case_id = api.post("/api/v1/cases", {"title": "Case"}).json()["id"]

    blank = api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "   "})
    huge = api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "x" * 100_001})
    bad_kind = api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "hi", "kind": "pdf"})

    assert blank.status_code == 422
    assert huge.status_code == 422
    assert bad_kind.status_code == 422


def test_viewer_can_read_but_not_write(api: ApiClient, make_user: UserFactory) -> None:
    owner = make_user("owner@example.com")
    make_user("viewer@example.com", role="viewer", workspace_id=owner.workspace_id)
    api.login("owner@example.com")
    case_id = api.post("/api/v1/cases", {"title": "Case"}).json()["id"]
    api.post("/api/v1/auth/logout")
    api.login("viewer@example.com")

    assert api.get(f"/api/v1/cases/{case_id}").status_code == 200
    assert api.post("/api/v1/cases", {"title": "No"}).status_code == 403
    assert api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "hi"}).status_code == 403


def test_other_workspaces_cases_are_404(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user, "a@example.com")
    case_id = api.post("/api/v1/cases", {"title": "Case A"}).json()["id"]
    api.post("/api/v1/auth/logout")
    _signed_in(api, make_user, "b@example.com")

    assert api.get(f"/api/v1/cases/{case_id}").status_code == 404
    assert api.get(f"/api/v1/cases/{case_id}/evidence").status_code == 404
    assert api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "hi"}).status_code == 404
    assert api.get("/api/v1/cases").json()["items"] == []


def test_writes_need_the_csrf_token(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user)

    response = api.http.post("/api/v1/cases", json={"title": "No token"})

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


def test_graph_of_a_case_before_any_run_is_empty(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in(api, make_user)
    case_id = api.post("/api/v1/cases", {"title": "Case"}).json()["id"]

    assert api.get(f"/api/v1/cases/{case_id}/graph").json() == {
        "nodes": [],
        "edges": [],
        "truncated": False,
        "total_nodes": 0,
    }
    assert api.get("/api/v1/cases/unknown/graph").status_code == 404


def test_cases_get_sequential_references_per_workspace_and_year(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    _signed_in(api, make_user)
    year = datetime.now(UTC).year
    refs = [api.post("/api/v1/cases", {"title": f"Case {i}"}).json()["reference"] for i in range(3)]
    other = make_user("ravi@example.com")

    assert refs == [f"VX-{year}-0001", f"VX-{year}-0002", f"VX-{year}-0003"]
    # Another workspace numbers its own cases; an earlier year does not continue the count.
    assert CaseRepository(db).next_reference(other.workspace_id, year) == f"VX-{year}-0001"
    assert CaseRepository(db).next_reference(_workspace_of(db), year - 1) == f"VX-{year - 1}-0001"
    listed = api.get("/api/v1/cases").json()["items"]
    assert [c["reference"] for c in listed] == refs[::-1]


def _workspace_of(db: Session) -> str:
    return db.exec(select(Case.workspace_id)).first() or ""
