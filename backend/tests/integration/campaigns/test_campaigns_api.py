"""Campaigns API: detection over real workspace data, naming, graph, benign cases, isolation."""

from sqlmodel import Session

from app.core.schemas import Entity
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.graph.seed import PHONE, PORTAL, seed_graph_case

TECHNOVA = Entity(
    type="Organization", value="technova solutions pvt ltd", raw="TechNova Solutions Pvt Ltd"
)
INVITE = "Your Naukri profile matches our opening, interview on Monday, no fee at any stage"
KYC = "SBI YONO account blocked today update PAN card KYC immediately using the link"


def _signed_in(api: ApiClient, make_user: UserFactory) -> str:
    workspace_id = make_user("asha@example.com").workspace_id
    api.login("asha@example.com")
    return workspace_id


def test_cases_sharing_a_phone_form_a_named_campaign_with_a_graph(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    first, _ = seed_graph_case(db, ws, "Data entry job offer", PHONE, TECHNOVA, risk="HIGH")
    second, _ = seed_graph_case(db, ws, "Joining fee request", PHONE, TECHNOVA, risk="CRITICAL")
    seed_graph_case(db, ws, "Unrelated customs call", risk="HIGH")

    [campaign] = api.get("/api/v1/campaigns").json()

    assert campaign["name"] == "TechNova Solutions Pvt Ltd"
    assert campaign["risk"] == "CRITICAL"
    assert {c["id"] for c in campaign["cases"]} == {first, second}
    assert campaign["shared_identifiers"] == [
        {
            "key": f"Phone:{PHONE.value}",
            "type": "Phone",
            "label": "+91 98••• ••210",
            "case_count": 2,
        }
    ]
    assert (campaign["identifier_links"], campaign["active_days"]) == (1, 1)
    # How the cases are linked, pair by pair, for the campaign page.
    [link] = campaign["links"]
    assert {link["a"], link["b"]} == {first, second}
    assert (link["reason"], link["label"], link["score"]) == ("identifier", "+91 98••• ••210", 1.0)
    member = campaign["cases"][0]
    assert {"predicted_next", "updated_at"} <= member.keys()
    graph = api.get(f"/api/v1/campaigns/{campaign['id']}/graph").json()
    assert {n["key"] for n in graph["nodes"]} == {
        f"Case:{first}",
        f"Case:{second}",
        f"Phone:{PHONE.value}",
    }
    assert {e["type"] for e in graph["edges"]} == {"SHARES"}
    assert api.get("/api/v1/campaigns/unknown/graph").status_code == 404


def test_similar_messages_link_cases_without_a_shared_identifier(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    seed_graph_case(db, ws, KYC, risk="HIGH")
    seed_graph_case(db, ws, KYC + " to avoid suspension", risk="MEDIUM")

    [campaign] = api.get("/api/v1/campaigns").json()

    assert (campaign["text_links"], campaign["identifier_links"]) == (1, 0)
    assert campaign["name"] == "Cases with similar messages"
    [link] = campaign["links"]
    assert (link["reason"], link["label"]) == ("text", None)
    assert 0 < link["score"] <= 1
    graph = api.get(f"/api/v1/campaigns/{campaign['id']}/graph").json()
    assert [e["type"] for e in graph["edges"]] == ["SIMILAR_TEXT"]


def test_benign_cases_naming_the_same_portal_never_form_a_campaign(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    for _ in range(3):
        seed_graph_case(db, ws, INVITE, PORTAL, risk="LOW")
    seed_graph_case(db, ws, INVITE, PHONE, risk="LOW")
    seed_graph_case(db, ws, "Fake job fee", PHONE, risk="HIGH")

    assert api.get("/api/v1/campaigns").json() == []


def test_campaigns_are_workspace_scoped(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    other = make_user("other@example.com").workspace_id
    seed_graph_case(db, other, "Theirs one", PHONE, risk="HIGH")
    seed_graph_case(db, other, "Theirs two", PHONE, risk="HIGH")
    ws = _signed_in(api, make_user)
    seed_graph_case(db, ws, "Mine", PHONE, risk="HIGH")

    assert api.get("/api/v1/campaigns").json() == []
