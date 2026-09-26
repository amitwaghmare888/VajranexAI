"""CSRF protection: every state-changing /api request needs a matching, signed token."""

import pytest
from fastapi.testclient import TestClient

from app.core.security import CsrfTokens
from tests.integration.auth.conftest import PASSWORD, ApiClient, UserFactory

LOGIN = "/api/v1/auth/login"
CREDENTIALS = {"email": "ravi@example.com", "password": PASSWORD}


@pytest.fixture
def csrf_client(client: TestClient, api: ApiClient, make_user: UserFactory) -> TestClient:
    """A client holding a CSRF cookie (fetched by `api`) and an existing user."""
    make_user("ravi@example.com")
    return client


def test_csrf_endpoint_sets_an_httponly_cookie_matching_the_body(client: TestClient) -> None:
    response = client.get("/api/v1/auth/csrf")

    token = response.json()["csrf_token"]
    cookie = next(c for c in response.headers.get_list("set-cookie") if c.startswith("vx_csrf="))
    assert f"vx_csrf={token}" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie


def test_request_without_header_is_rejected(csrf_client: TestClient) -> None:
    response = csrf_client.post(LOGIN, json=CREDENTIALS)

    assert response.status_code == 403
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "csrf_failed"


def test_header_that_does_not_match_the_cookie_is_rejected(
    csrf_client: TestClient, api: ApiClient
) -> None:
    other_valid_token = CsrfTokens("test-secret-" + "x" * 40).issue()
    assert other_valid_token != api.csrf

    response = csrf_client.post(
        LOGIN, json=CREDENTIALS, headers={"X-CSRF-Token": other_valid_token}
    )

    assert response.status_code == 403


def test_forged_cookie_and_header_pair_is_rejected(
    client: TestClient, make_user: UserFactory
) -> None:
    make_user("ravi@example.com")
    forged = "attacker-chosen-nonce.bogus-signature"

    response = client.post(
        LOGIN,
        json=CREDENTIALS,
        headers={"X-CSRF-Token": forged, "Cookie": f"vx_csrf={forged}"},
    )

    assert response.status_code == 403


def test_matching_token_is_accepted(api: ApiClient, make_user: UserFactory) -> None:
    make_user("ravi@example.com")

    assert api.login("ravi@example.com").status_code == 200


@pytest.mark.parametrize("path", ["/api/v1/auth/logout", "/api/v1/auth/refresh"])
def test_signed_in_state_changes_also_require_the_token(
    api: ApiClient, make_user: UserFactory, client: TestClient, path: str
) -> None:
    make_user("ravi@example.com")
    api.login("ravi@example.com")

    assert client.post(path).status_code == 403
    assert api.get("/api/v1/auth/me").status_code == 200  # session untouched


def test_safe_methods_and_health_probes_need_no_token(client: TestClient) -> None:
    assert client.get("/api/v1/auth/csrf").status_code == 200
    assert client.get("/health/live").status_code == 200
