"""Quick Check is rate-limited per user (QUICK_CHECK_RATE_LIMIT_*), with a clear message."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from tests.conftest import FakeClock
from tests.integration.conftest import ApiClient, UserFactory

QUICK_CHECK = "/api/v1/quick-check"
MESSAGE = {"text": "Your KYC is pending, share the OTP now"}


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={"quick_check_rate_limit_attempts": 2, "quick_check_rate_limit_window_seconds": 60}
    )


def test_the_third_check_in_a_minute_is_refused_for_that_user_only(
    api: ApiClient, make_user: UserFactory, client: TestClient, clock: FakeClock
) -> None:
    workspace_id = make_user("asha@example.com").workspace_id
    make_user("ravi@example.com", workspace_id=workspace_id)
    api.login("asha@example.com")
    assert [api.post(QUICK_CHECK, MESSAGE).status_code for _ in range(2)] == [200, 200]

    blocked = api.post(QUICK_CHECK, MESSAGE)

    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "60"
    assert blocked.json()["code"] == "rate_limited"
    assert blocked.json()["detail"] == "Too many Quick Checks. Try again in 60 seconds."
    other = ApiClient(TestClient(client.app))
    other.login("ravi@example.com")
    assert other.post(QUICK_CHECK, MESSAGE).status_code == 200
    clock.advance(seconds=61)
    assert api.post(QUICK_CHECK, MESSAGE).status_code == 200
