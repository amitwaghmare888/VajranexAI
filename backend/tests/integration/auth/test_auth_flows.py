"""Sign up, sign in, current user, sign out and refresh through the HTTP API."""

from fastapi import FastAPI
from sqlmodel import Session, col, select

from app.repositories.models import AuditLogEntry, User
from tests.conftest import FakeClock
from tests.integration.auth.conftest import PASSWORD, ApiClient, UserFactory

SIGNUP = {
    "name": "Asha Rao",
    "email": "Asha@Example.com",
    "password": PASSWORD,
    "workspace_name": "Cyber Cell Navi Mumbai",
}


def _actions(db: Session) -> list[str]:
    entries = db.exec(select(AuditLogEntry).order_by(col(AuditLogEntry.created_at)))
    return [entry.action for entry in entries]


def test_signup_creates_admin_in_new_workspace_and_signs_in(api: ApiClient, db: Session) -> None:
    response = api.post("/api/v1/auth/signup", SIGNUP)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "asha@example.com"
    assert body["role"] == "admin"
    assert body["workspace"]["name"] == "Cyber Cell Navi Mumbai"
    assert "token" not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert api.get("/api/v1/auth/me").json()["id"] == body["id"]
    assert _actions(db) == ["signup"]


def test_session_cookies_are_httponly_lax_and_path_scoped(api: ApiClient) -> None:
    response = api.post("/api/v1/auth/signup", SIGNUP)

    cookies = response.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith("vx_access="))
    refresh = next(c for c in cookies if c.startswith("vx_refresh="))
    for cookie in (access, refresh):
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
        assert "Secure" not in cookie  # test env; production sets Secure
    assert "Path=/api;" in access or access.endswith("Path=/api")
    assert "Path=/api/v1/auth" in refresh


def test_signup_with_taken_email_is_rejected_generically(api: ApiClient) -> None:
    api.post("/api/v1/auth/signup", SIGNUP)

    response = api.post("/api/v1/auth/signup", {**SIGNUP, "email": "asha@example.com"})

    assert response.status_code == 422
    assert response.json()["detail"] == "Could not create an account with these details."


def test_password_policy_is_enforced_with_one_message(api: ApiClient) -> None:
    for password in ("short", "x" * 129):
        response = api.post("/api/v1/auth/signup", {**SIGNUP, "password": password})

        assert response.status_code == 422
        assert response.json()["errors"][0]["msg"] == "Password must be 10 to 128 characters long."


def test_login_me_and_logout(api: ApiClient, make_user: UserFactory, db: Session) -> None:
    user = make_user("ravi@example.com")

    login = api.login("RAVI@example.com")
    assert login.status_code == 200
    me = api.get("/api/v1/auth/me").json()
    assert me["id"] == user.id
    assert me["role"] == "investigator"

    logout = api.post("/api/v1/auth/logout")
    assert logout.status_code == 204
    assert api.get("/api/v1/auth/me").status_code == 401
    assert api.post("/api/v1/auth/refresh").status_code == 401
    assert _actions(db) == ["login", "logout"]


def test_wrong_password_and_unknown_email_get_the_same_generic_error(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    user = make_user("ravi@example.com")

    wrong = api.login("ravi@example.com", "not the password")
    unknown = api.login("nobody@example.com")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Invalid email or password."
    failed = db.exec(select(AuditLogEntry).where(AuditLogEntry.action == "login_failed")).all()
    assert sorted((e.target_id or "", e.detail_json["reason"]) for e in failed) == sorted(
        [(user.id, "invalid_credentials"), ("", "invalid_credentials")]
    )
    assert "nobody@example.com" not in str([e.detail_json for e in failed])


def test_access_token_expires_after_15_minutes_and_refresh_renews_it(
    api: ApiClient, make_user: UserFactory, clock: FakeClock
) -> None:
    make_user("ravi@example.com")
    api.login("ravi@example.com")

    clock.advance(minutes=16)
    assert api.get("/api/v1/auth/me").status_code == 401

    assert api.post("/api/v1/auth/refresh").status_code == 200
    assert api.get("/api/v1/auth/me").status_code == 200


def test_refresh_token_expires_after_7_days(
    api: ApiClient, make_user: UserFactory, clock: FakeClock
) -> None:
    make_user("ravi@example.com")
    api.login("ravi@example.com")
    token = api.cookie("vx_refresh")
    assert token is not None

    clock.advance(days=7, seconds=1)

    assert api.refresh_with(token).status_code == 401


def test_deactivated_user_is_rejected_by_login_me_and_refresh(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    seeded = make_user("ravi@example.com")
    api.login("ravi@example.com")
    user = db.get(User, seeded.id)
    assert user is not None
    user.is_active = False
    db.add(user)
    db.commit()

    assert api.get("/api/v1/auth/me").status_code == 401
    assert api.post("/api/v1/auth/refresh").status_code == 401
    login = api.login("ravi@example.com")
    assert login.status_code == 401
    assert login.json()["detail"] == "Invalid email or password."


def test_signup_can_be_disabled(api: ApiClient, app: FastAPI) -> None:
    app.state.settings = app.state.settings.model_copy(update={"signup_enabled": False})

    assert api.post("/api/v1/auth/signup", SIGNUP).status_code == 403
