"""Login rate limiting, role checks, workspace isolation and the audit trail."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.repositories.cases import CaseRepository
from app.repositories.models import AuditLogEntry, Role
from tests.conftest import FakeClock
from tests.integration.conftest import PASSWORD, ApiClient, UserFactory


def test_sixth_login_attempt_in_a_minute_is_rate_limited(
    api: ApiClient, make_user: UserFactory, clock: FakeClock, db: Session
) -> None:
    make_user("ravi@example.com")
    for _ in range(5):
        assert api.login("ravi@example.com", "wrong password").status_code == 401

    blocked = api.login("ravi@example.com")  # even the right password is refused now

    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limited"
    assert int(blocked.headers["retry-after"]) > 0
    reasons = [
        e.detail_json["reason"]
        for e in db.exec(select(AuditLogEntry).where(AuditLogEntry.action == "login_failed"))
    ]
    assert reasons.count("rate_limited") == 1

    clock.advance(seconds=61)
    assert api.login("ravi@example.com").status_code == 200


def test_rate_limit_is_per_ip_and_email(api: ApiClient, make_user: UserFactory) -> None:
    make_user("ravi@example.com")
    make_user("meera@example.com")
    for _ in range(5):
        api.login("ravi@example.com", "wrong password")

    assert api.login("ravi@example.com").status_code == 429
    assert api.login("meera@example.com").status_code == 200


def test_signup_is_rate_limited_per_ip(api: ApiClient) -> None:
    statuses = [
        api.post(
            "/api/v1/auth/signup",
            {
                "name": "User",
                "email": f"user{i}@example.com",
                "password": PASSWORD,
                "workspace_name": "WS",
            },
        ).status_code
        for i in range(6)
    ]

    assert statuses == [201] * 5 + [429]


def _signed_in_as(api: ApiClient, make_user: UserFactory, role: Role) -> None:
    make_user(f"{role}@example.com", role=role)
    assert api.login(f"{role}@example.com").status_code == 200


def test_admin_can_read_the_audit_log(api: ApiClient, make_user: UserFactory) -> None:
    _signed_in_as(api, make_user, "admin")

    response = api.get("/api/v1/workspace/audit-log")

    assert response.status_code == 200
    assert [entry["action"] for entry in response.json()["items"]] == ["login"]


def test_investigator_and_viewer_cannot_read_the_audit_log(
    api: ApiClient, make_user: UserFactory, client: TestClient
) -> None:
    roles: tuple[Role, ...] = ("investigator", "viewer")
    for role in roles:
        _signed_in_as(api, make_user, role)

        response = api.get("/api/v1/workspace/audit-log")

        assert response.status_code == 403
        assert response.json()["code"] == "forbidden"
        api.post("/api/v1/auth/logout")


def test_protected_endpoints_require_a_session(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/workspace/audit-log").status_code == 401
    assert client.get("/api/v1/cases/any-id").status_code == 401


def test_user_of_workspace_a_gets_404_for_a_case_of_workspace_b(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    user_a = make_user("a@example.com")
    user_b = make_user("b@example.com")
    case_a = CaseRepository(db).create(workspace_id=user_a.workspace_id, title="Case A")
    case_b = CaseRepository(db).create(workspace_id=user_b.workspace_id, title="Case B")
    db.commit()
    api.login("a@example.com")

    own = api.get(f"/api/v1/cases/{case_a.id}")
    foreign = api.get(f"/api/v1/cases/{case_b.id}")
    missing = api.get("/api/v1/cases/does-not-exist")

    assert own.status_code == 200
    assert own.json()["title"] == "Case A"
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json()["detail"] == missing.json()["detail"] == "Case not found"


def test_audit_log_only_shows_the_callers_workspace(api: ApiClient, make_user: UserFactory) -> None:
    make_user("other@example.com")
    api.login("other@example.com")
    api.post("/api/v1/auth/logout")
    _signed_in_as(api, make_user, "admin")

    actions = [entry["action"] for entry in api.get("/api/v1/workspace/audit-log").json()["items"]]

    assert actions == ["login"]
