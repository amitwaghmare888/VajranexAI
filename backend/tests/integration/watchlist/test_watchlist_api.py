"""Watchlist API: CRUD, normalisation, roles, audit, tenant isolation, graph and profile marks."""

from sqlmodel import Session, select

from app.repositories.models import AuditLogEntry
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.graph.seed import PHONE, seed_graph_case

PHONE_ENTRY = {
    "type": "Phone",
    "value": "+91 98765 43210",
    "status": "malicious",
    "note": "HR scam",
}


def _investigator(api: ApiClient, make_user: UserFactory) -> str:
    workspace_id = make_user("asha@example.com").workspace_id
    api.login("asha@example.com")
    return workspace_id


def test_an_investigator_adds_changes_and_removes_an_entry(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    _investigator(api, make_user)

    created = api.post("/api/v1/watchlist", PHONE_ENTRY)
    assert created.status_code == 201
    entry = created.json()
    assert entry["entity_key"] == "Phone:+919876543210"
    assert (entry["label"], entry["status"], entry["note"]) == (
        "+91 98••• ••210",
        "malicious",
        "HR scam",
    )
    assert (entry["match_count"], entry["recent_matches"]) == (0, [])
    assert entry["added_by"]

    duplicate = api.post("/api/v1/watchlist", {**PHONE_ENTRY, "value": "09876543210"})
    assert duplicate.status_code == 409
    invalid = api.post("/api/v1/watchlist", {**PHONE_ENTRY, "value": "not a phone"})
    assert invalid.status_code == 422
    assert invalid.json()["detail"] == "Not a valid phone number: check the value"
    bad_url = api.post("/api/v1/watchlist", {**PHONE_ENTRY, "type": "URL", "value": "no url"})
    assert bad_url.json()["detail"] == "Not a valid URL: check the value"  # QA-17
    assert api.post("/api/v1/watchlist", {**PHONE_ENTRY, "type": "Person"}).status_code == 422

    changed = api.patch(f"/api/v1/watchlist/{entry['id']}", {"status": "suspicious"}).json()
    assert (changed["status"], changed["note"]) == ("suspicious", "HR scam")
    listed = api.get("/api/v1/watchlist?status=suspicious&q=hr").json()
    assert [i["id"] for i in listed["items"]] == [entry["id"]]
    assert api.get("/api/v1/watchlist?type=URL").json()["items"] == []

    assert api.delete(f"/api/v1/watchlist/{entry['id']}").status_code == 204
    assert api.get("/api/v1/watchlist").json()["items"] == []
    audits = db.exec(
        select(AuditLogEntry).where(AuditLogEntry.target_type == "watchlist_entry")
    ).all()
    assert [a.action for a in audits] == ["create", "update", "delete"]
    assert all("note" not in a.detail_json and "HR scam" not in str(a.detail_json) for a in audits)


def test_viewers_read_but_never_change_the_watchlist(
    api: ApiClient, make_user: UserFactory
) -> None:
    owner = make_user("asha@example.com")
    make_user("vik@example.com", role="viewer", workspace_id=owner.workspace_id)
    api.login("asha@example.com")
    entry = api.post("/api/v1/watchlist", PHONE_ENTRY).json()
    api.post("/api/v1/auth/logout")
    api.login("vik@example.com")

    assert [i["id"] for i in api.get("/api/v1/watchlist").json()["items"]] == [entry["id"]]
    assert (
        api.post("/api/v1/watchlist", {**PHONE_ENTRY, "value": "+91 90000 12345"}).status_code
        == 403
    )
    assert api.patch(f"/api/v1/watchlist/{entry['id']}", {"note": "x"}).status_code == 403
    assert api.delete(f"/api/v1/watchlist/{entry['id']}").status_code == 403


def test_another_workspace_cannot_see_or_change_an_entry(
    api: ApiClient, make_user: UserFactory
) -> None:
    make_user("other@example.com")
    api.login("other@example.com")
    theirs = api.post("/api/v1/watchlist", PHONE_ENTRY).json()
    api.post("/api/v1/auth/logout")
    _investigator(api, make_user)

    assert api.get("/api/v1/watchlist").json()["items"] == []
    assert api.patch(f"/api/v1/watchlist/{theirs['id']}", {"note": "x"}).status_code == 404
    assert api.delete(f"/api/v1/watchlist/{theirs['id']}").status_code == 404
    assert api.post("/api/v1/watchlist", PHONE_ENTRY).status_code == 201  # their entry is theirs


def test_graph_nodes_and_profiles_carry_the_watchlist_status(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _investigator(api, make_user)
    case_id, _ = seed_graph_case(db, ws, "Job", PHONE)
    entry = api.post("/api/v1/watchlist", PHONE_ENTRY).json()

    graph = api.get(f"/api/v1/cases/{case_id}/graph").json()
    phone = next(n for n in graph["nodes"] if n["key"] == entry["entity_key"])
    profile = api.get(f"/api/v1/entities/{entry['entity_key']}").json()

    mark = {"entry_id": entry["id"], "status": "malicious", "note": "HR scam"}
    assert phone["watchlist"] == mark
    assert profile["node"]["watchlist"] == mark
    assert all(n["watchlist"] is None for n in graph["nodes"] if n["key"] != entry["entity_key"])
