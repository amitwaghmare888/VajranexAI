"""Settings > Integrations: source status without keys, and the audited offline-mode switch."""

import pytest
from pydantic import SecretStr
from sqlmodel import Session, select

from app.core.config import Settings
from app.repositories.models import AuditLogEntry
from tests.integration.conftest import ApiClient, UserFactory

VT_KEY = "vt-test-key-0123456789abcdef"
URL = "/api/v1/workspace/integrations"
OFFLINE = "/api/v1/workspace/offline-mode"


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={"threat_intel_enabled": True, "virustotal_api_key": SecretStr(VT_KEY)}
    )


def test_every_source_shows_its_status_and_never_a_key(
    api: ApiClient, make_user: UserFactory
) -> None:
    make_user("asha@example.com")
    api.login("asha@example.com")

    response = api.get(URL)

    assert response.status_code == 200
    assert VT_KEY not in response.text
    body = response.json()
    sources = {s["source"]: s for s in body["threat_intel"]}
    assert list(sources) == [
        "virustotal", "safe_browsing", "urlhaus", "abuseipdb", "ipqs_url", "ipqs_phone"
    ]  # fmt: skip
    vt = sources["virustotal"]
    assert (vt["label"], vt["configured"], vt["mode"], vt["circuit"]) == (
        "VirusTotal", True, "live", "closed"
    )  # fmt: skip
    assert (vt["used"], vt["budget"], vt["budget_period"], vt["over_budget"]) == (
        0,
        500,
        "day",
        False,
    )
    assert (vt["cache_hits"], vt["failures"]) == (0, 0)
    assert sources["safe_browsing"]["configured"] is False
    assert body["offline_mode"] is False
    assert body["ai_gateway"]["status"] == "disabled"  # LLM off in tests
    assert body["ai_gateway_endpoint"] == "localhost:20128"
    assert body["decision_backend_active"] == "rules"


def test_only_admins_switch_offline_mode_and_it_is_audited(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    make_user("asha@example.com")
    admin = make_user("root@example.com", role="admin")
    api.login("asha@example.com")
    denied = api.put(OFFLINE, {"enabled": True})
    api.login(admin.email)

    switched = api.put(OFFLINE, {"enabled": True})
    again = api.put(OFFLINE, {"enabled": True})  # no change, no second audit row
    body = api.get(URL).json()

    assert denied.status_code == 403
    assert switched.json() == {"offline_mode": True}
    assert again.status_code == 200
    assert body["offline_mode"] is True
    assert {s["mode"] for s in body["threat_intel"]} == {"disabled"}
    audits = db.exec(
        select(AuditLogEntry).where(AuditLogEntry.target_id == admin.workspace_id)
    ).all()
    assert [(a.action, a.detail_json) for a in audits] == [("update", {"offline_mode": True})]


def test_offline_mode_is_per_workspace(api: ApiClient, make_user: UserFactory) -> None:
    admin = make_user("root@example.com", role="admin")
    make_user("ravi@example.com")  # another workspace
    api.login(admin.email)
    api.put(OFFLINE, {"enabled": True})
    api.login("ravi@example.com")

    assert api.get(URL).json()["offline_mode"] is False
