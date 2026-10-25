"""Quick Check with threat intelligence on (recorded fixtures): a lone link gets the same
claims as an investigation of it."""

import pytest

from app.core.config import Settings
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.quick_check.test_quick_check_api import (
    QUICK_CHECK,
    _as_quick_check,
    _investigate,
    _shown,
    _signed_in,
)

SAFE_BROWSING_TEST_PAGE = "http://testsafebrowsing.appspot.com/s/phishing.html"


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"threat_intel_enabled": True, "use_fixtures": True})


def test_a_flagged_link_matches_an_investigation_of_it(
    api: ApiClient, make_user: UserFactory
) -> None:
    _signed_in(api, make_user)

    result = api.post(QUICK_CHECK, {"text": SAFE_BROWSING_TEST_PAGE}).json()
    report = _investigate(api, {"urls": [SAFE_BROWSING_TEST_PAGE]})

    assert result["input_kind"] == "url"
    assert result["claims"]
    assert any(i["threat_intel"] for i in result["identifiers"])
    assert _shown(result) == _as_quick_check(report)
