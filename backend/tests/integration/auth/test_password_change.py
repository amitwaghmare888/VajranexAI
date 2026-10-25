"""Settings > Security: change your own password; other sessions end at once."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.repositories.models import AuditLogEntry
from tests.conftest import FakeClock
from tests.integration.conftest import PASSWORD, ApiClient, UserFactory

PASSWORD_URL = "/api/v1/auth/password"
NEW_PASSWORD = "a much longer new passphrase"


def test_a_password_change_signs_out_other_sessions_and_keeps_this_one(
    api: ApiClient, make_user: UserFactory, client: TestClient, clock: FakeClock, db: Session
) -> None:
    make_user("asha@example.com")
    other = ApiClient(TestClient(client.app))
    other.login("asha@example.com")
    clock.advance(seconds=1)
    api.login("asha@example.com")

    changed = api.post(PASSWORD_URL, {"current_password": PASSWORD, "new_password": NEW_PASSWORD})

    assert changed.status_code == 200
    assert changed.headers["Cache-Control"] == "no-store"
    assert api.get("/api/v1/auth/me").status_code == 200  # this session continues
    assert other.get("/api/v1/auth/me").status_code == 401  # its access token is refused now
    assert other.post("/api/v1/auth/refresh").status_code == 401
    assert other.login("asha@example.com").status_code == 401
    assert other.login("asha@example.com", NEW_PASSWORD).status_code == 200
    [entry] = db.exec(select(AuditLogEntry).where(AuditLogEntry.action == "password_change"))
    assert entry.detail_json == {}  # never the password


def test_the_current_password_and_the_sign_up_policy_are_required(
    api: ApiClient, make_user: UserFactory
) -> None:
    make_user("asha@example.com")
    api.login("asha@example.com")

    wrong = api.post(PASSWORD_URL, {"current_password": "nope", "new_password": NEW_PASSWORD})
    short = api.post(PASSWORD_URL, {"current_password": PASSWORD, "new_password": "short"})
    same = api.post(PASSWORD_URL, {"current_password": PASSWORD, "new_password": PASSWORD})

    assert (wrong.status_code, wrong.json()["detail"]) == (
        422,
        "The current password is not correct.",
    )
    assert short.status_code == 422
    assert same.json()["detail"] == "Choose a new password that differs from the current one."
    assert api.login("asha@example.com").status_code == 200  # unchanged


def test_guessing_the_current_password_is_rate_limited(
    api: ApiClient, make_user: UserFactory
) -> None:
    make_user("asha@example.com")
    api.login("asha@example.com")
    body = {"current_password": "guess", "new_password": NEW_PASSWORD}

    codes = [api.post(PASSWORD_URL, body).status_code for _ in range(6)]

    assert codes == [422] * 5 + [429]


def test_a_password_change_requires_a_session(api: ApiClient) -> None:
    body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert api.post(PASSWORD_URL, body).status_code == 401
