"""`GET /auth/session`: always 200, so the signed-out app makes no failing requests."""

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.repositories.models import User
from tests.conftest import FakeClock
from tests.integration.auth.conftest import ApiClient, UserFactory

SESSION = "/api/v1/auth/session"


def test_signed_out_visitor_gets_200_and_no_refresh_hint(client: TestClient) -> None:
    response = client.get(SESSION)

    assert response.status_code == 200
    assert response.json() == {"authenticated": False, "can_refresh": False, "account": None}
    assert response.headers["cache-control"] == "no-store"


def test_signed_in_user_gets_the_account(api: ApiClient, make_user: UserFactory) -> None:
    user = make_user("ravi@example.com")
    api.login("ravi@example.com")

    body = api.get(SESSION).json()

    assert body["authenticated"] is True
    assert body["can_refresh"] is False
    assert body["account"]["id"] == user.id
    assert body["account"]["workspace"]["id"] == user.workspace_id


def test_expired_access_with_refresh_cookie_hints_a_refresh(
    api: ApiClient, make_user: UserFactory, clock: FakeClock
) -> None:
    make_user("ravi@example.com")
    api.login("ravi@example.com")
    clock.advance(minutes=16)

    hinted = api.get(SESSION).json()
    assert hinted == {"authenticated": False, "can_refresh": True, "account": None}

    assert api.post("/api/v1/auth/refresh").status_code == 200
    assert api.get(SESSION).json()["authenticated"] is True


def test_me_still_returns_401_when_signed_out(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401


def test_deactivated_user_is_reported_signed_out(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    seeded = make_user("ravi@example.com")
    api.login("ravi@example.com")
    user = db.get(User, seeded.id)
    assert user is not None
    user.is_active = False
    db.add(user)
    db.commit()

    assert api.get(SESSION).json()["authenticated"] is False
