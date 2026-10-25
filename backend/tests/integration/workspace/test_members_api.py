"""Settings > Workspace: rename, members, roles, deactivation, and the audit log for admins."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.errors import ValidationFailed
from app.repositories.models import AuditLogEntry, User
from app.services.auth_service import Principal
from app.services.workspace_service import LAST_ADMIN_MESSAGE, WorkspaceService
from tests.conftest import FakeClock
from tests.integration.conftest import ApiClient, SeededUser, UserFactory

MEMBERS = "/api/v1/workspace/members"
AUDIT = "/api/v1/workspace/audit-log"


def _team(api: ApiClient, make_user: UserFactory) -> tuple[SeededUser, SeededUser, SeededUser]:
    admin = make_user("admin@example.com", "admin")
    asha = make_user("asha@example.com", "investigator", admin.workspace_id)
    vik = make_user("vik@example.com", "viewer", admin.workspace_id)
    api.login("admin@example.com")
    return admin, asha, vik


def _audit(db: Session, action: str) -> list[AuditLogEntry]:
    db.expire_all()
    return list(db.exec(select(AuditLogEntry).where(AuditLogEntry.action == action)))


def test_every_member_sees_the_members_with_joined_and_last_active(
    api: ApiClient, make_user: UserFactory, client: TestClient
) -> None:
    _team(api, make_user)
    make_user("outsider@example.com")  # another workspace

    viewer = ApiClient(TestClient(client.app))
    viewer.login("vik@example.com")
    members = viewer.get(MEMBERS).json()

    assert [(m["email"], m["role"], m["is_active"]) for m in members] == [
        ("admin@example.com", "admin", True),
        ("asha@example.com", "investigator", True),
        ("vik@example.com", "viewer", True),
    ]
    by_email = {m["email"]: m for m in members}
    assert by_email["asha@example.com"]["last_active_at"] is None  # never signed in
    assert by_email["vik@example.com"]["last_active_at"] is not None
    assert by_email["admin@example.com"]["joined_at"]


def test_an_admin_renames_the_workspace_and_it_is_audited(
    api: ApiClient, make_user: UserFactory, db: Session, client: TestClient
) -> None:
    _team(api, make_user)

    renamed = api.patch("/api/v1/workspace", {"name": "  Cyber Cell Navi Mumbai "})

    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Cyber Cell Navi Mumbai"
    assert api.get("/api/v1/auth/me").json()["workspace"]["name"] == "Cyber Cell Navi Mumbai"
    [entry] = _audit(db, "update")
    assert (entry.target_type, entry.detail_json["to"]) == ("workspace", "Cyber Cell Navi Mumbai")
    assert api.patch("/api/v1/workspace", {"name": "  "}).status_code == 422
    investigator = ApiClient(TestClient(client.app))
    investigator.login("asha@example.com")
    assert investigator.patch("/api/v1/workspace", {"name": "Mine"}).status_code == 403


def test_a_role_change_applies_on_the_next_request_and_is_audited(
    api: ApiClient, make_user: UserFactory, db: Session, client: TestClient
) -> None:
    _, asha, _ = _team(api, make_user)
    member = ApiClient(TestClient(client.app))
    member.login("asha@example.com")
    assert member.post("/api/v1/cases", {"title": "Before"}).status_code == 201

    changed = api.patch(f"{MEMBERS}/{asha.id}", {"role": "viewer"})

    assert changed.status_code == 200
    assert changed.json()["role"] == "viewer"
    assert member.post("/api/v1/cases", {"title": "After"}).status_code == 403
    [entry] = _audit(db, "role_change")
    assert (entry.target_id, entry.detail_json) == (
        asha.id,
        {"from": "investigator", "to": "viewer"},
    )
    assert member.patch(f"{MEMBERS}/{asha.id}", {"role": "admin"}).status_code == 403


def test_deactivation_ends_sessions_at_once_and_reactivation_restores_sign_in(
    api: ApiClient, make_user: UserFactory, db: Session, client: TestClient
) -> None:
    _, asha, _ = _team(api, make_user)
    member = ApiClient(TestClient(client.app))
    member.login("asha@example.com")

    off = api.patch(f"{MEMBERS}/{asha.id}", {"is_active": False})

    assert off.json()["is_active"] is False
    assert member.get("/api/v1/auth/me").status_code == 401
    assert member.post("/api/v1/auth/refresh").status_code == 401
    assert member.login("asha@example.com").status_code == 401
    on = api.patch(f"{MEMBERS}/{asha.id}", {"is_active": True})
    assert on.json()["is_active"] is True
    assert member.login("asha@example.com").status_code == 200
    assert [len(_audit(db, a)) for a in ("deactivate", "reactivate")] == [1, 1]


def test_admins_cannot_change_themselves_or_members_of_other_workspaces(
    api: ApiClient, make_user: UserFactory
) -> None:
    admin, _, _ = _team(api, make_user)
    outsider = make_user("outsider@example.com", "investigator")

    own_role = api.patch(f"{MEMBERS}/{admin.id}", {"role": "viewer"})
    own_state = api.patch(f"{MEMBERS}/{admin.id}", {"is_active": False})

    assert own_role.status_code == own_state.status_code == 422
    assert "your own" in own_role.json()["detail"]
    assert api.patch(f"{MEMBERS}/{outsider.id}", {"role": "viewer"}).status_code == 404
    assert api.patch(f"{MEMBERS}/{admin.id}", {"role": "owner"}).status_code == 422


def test_the_last_active_admin_is_never_demoted_or_deactivated(
    make_user: UserFactory, db: Session
) -> None:
    # Reachable only when the caller lost the admin role meanwhile (their request was already
    # authorised); the service still refuses to leave the workspace without an admin.
    admin = make_user("admin@example.com", "admin")
    caller = make_user("former@example.com", "investigator", admin.workspace_id)
    service = WorkspaceService(db)
    principal = Principal(user_id=caller.id, workspace_id=admin.workspace_id, role="admin")

    for change in ({"role": "viewer", "active": None}, {"role": None, "active": False}):
        with pytest.raises(ValidationFailed, match=LAST_ADMIN_MESSAGE):
            service.update_member(principal, admin.id, ip=None, **change)  # type: ignore[arg-type]
    stored = db.get(User, admin.id)
    assert stored is not None
    assert (stored.role, stored.is_active) == ("admin", True)


def test_the_audit_log_pages_filters_and_names_the_actor(
    api: ApiClient, make_user: UserFactory, client: TestClient, clock: FakeClock
) -> None:
    admin, asha, _ = _team(api, make_user)
    member = ApiClient(TestClient(client.app))
    for _ in range(3):
        clock.advance(seconds=1)
        member.login("asha@example.com")
    clock.advance(seconds=1)
    api.patch(f"{MEMBERS}/{asha.id}", {"role": "viewer"})

    first = api.get(f"{AUDIT}?limit=2").json()
    second = api.get(f"{AUDIT}?limit=2&cursor={first['next_cursor']}").json()
    logins = api.get(f"{AUDIT}?action=login&actor={asha.id}").json()

    assert [e["action"] for e in first["items"]] == ["role_change", "login"]
    assert first["items"][0]["actor_name"] == "admin"
    assert first["items"][0]["actor_email"] == "admin@example.com"
    assert [e["action"] for e in second["items"]] == ["login", "login"]
    assert [e["actor_user_id"] for e in logins["items"]] == [asha.id] * 3
    assert logins["next_cursor"] is None
    assert api.get(f"{AUDIT}?cursor=missing").status_code == 422
    assert admin.id in {e["actor_user_id"] for e in api.get(AUDIT).json()["items"]}
