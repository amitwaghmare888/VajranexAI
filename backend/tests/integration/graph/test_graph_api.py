"""Graph API: case graph by depth, the capped workspace graph, neighbourhoods, isolation."""

from typing import Any

from sqlmodel import Session

from app.core.hashing import sha256_bytes
from app.core.schemas import AgentFinding, Entity, Relation
from app.kg.graph_view import MAX_VIEW_NODES
from app.kg.sqlite_store import SqliteGraphStore
from app.kg.store import rows_for_finding
from app.repositories.artifacts import ArtifactRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.tool_runs import ToolRunRepository
from tests.integration.conftest import ApiClient, UserFactory

PHONE = Entity(type="Phone", value="+919876543210", raw="+91 98765 43210")
URL = Entity(type="URL", value="https://technova-careers.in/apply", raw="technova-careers.in/apply")
DOMAIN = Entity(type="Domain", value="technova-careers.in", raw="technova-careers.in")
PORTAL = Entity(type="Organization", value="naukri", raw="Naukri")
OTHER_DOMAIN = Entity(type="Domain", value="bitprofit-india.xyz", raw="bitprofit-india.xyz")


def seed_graph_case(
    db: Session,
    workspace_id: str,
    title: str,
    *entities: Entity,
    relations: list[Relation] | None = None,
    risk: str | None = None,
) -> tuple[str, str]:
    """A case with one text evidence item whose finding mentions `entities`; (case, evidence)."""
    case = CaseRepository(db).create(workspace_id=workspace_id, title=title)
    case.risk_level = risk
    evidence = EvidenceRepository(db).create(
        workspace_id=workspace_id,
        case_id=case.id,
        kind="text",
        source_name="Pasted text",
        sha256=sha256_bytes(title.encode()),
        content_text=title,
        size_bytes=len(title),
    )
    finding = AgentFinding(
        agent="text_agent",
        evidence_id=evidence.id,
        tool_run_ids=[],
        entities=list(entities),
        relations=relations or [],
        signals=[],
        stage_hints=[],
        summary="",
    )
    nodes, edges = rows_for_finding(case.id, finding)
    SqliteGraphStore(db).upsert(workspace_id, case.id, nodes, edges)
    db.commit()
    return case.id, evidence.id


def seed_verdict(
    db: Session, workspace_id: str, case_id: str, evidence_id: str, **payload: Any
) -> None:
    """A `ti_verdict` artifact (as the URL agent records one) about `payload["indicator"]`."""
    run = ToolRunRepository(db).start(
        workspace_id=workspace_id,
        case_id=case_id,
        tool="threat_intel",
        tool_version="1",
        evidence_id=evidence_id,
    )
    ArtifactRepository(db).create(
        workspace_id=workspace_id,
        tool_run_id=run.id,
        kind="ti_verdict",
        payload=payload,
        span_text=payload["indicator"],
    )
    db.commit()


def _nodes(graph: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {node["key"]: node for node in graph["nodes"]}


def _signed_in(api: ApiClient, make_user: UserFactory, email: str = "asha@example.com") -> str:
    workspace_id = make_user(email).workspace_id
    api.login(email)
    return workspace_id


def test_case_graph_has_safe_labels_types_and_the_artifacts_behind_edges(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    hosted = Relation(src=URL, rel="HOSTED_ON", dst=DOMAIN)
    case_id, evidence_id = seed_graph_case(
        db, ws, "Job", PHONE, URL, DOMAIN, relations=[hosted], risk="HIGH"
    )
    malicious = {"source": "virustotal", "verdict": "malicious", "status": "fixture"}
    unanswered = {"source": "urlhaus", "verdict": "unknown", "status": "not_configured"}
    for payload in (malicious, unanswered):
        seed_verdict(db, ws, case_id, evidence_id, indicator=URL.value, **payload)

    graph = api.get(f"/api/v1/cases/{case_id}/graph").json()

    nodes = _nodes(graph)
    phone = nodes["Phone:+919876543210"]
    assert phone["label"] == "+91 98••• ••210"
    assert (phone["risk"], phone["case_count"], phone["cross_case"]) == ("HIGH", 1, False)
    url = nodes[f"URL:{URL.value}"]
    assert url["label"] == "technova-careers[.]in/apply"
    assert url["value"] == URL.value
    assert [(v["source"], v["verdict"]) for v in url["threat_intel"]] == [
        ("VirusTotal", "malicious")
    ]
    assert url["degree"] == 2  # MENTIONS and HOSTED_ON
    case_node = nodes[f"Case:{case_id}"]
    assert case_node["label"].startswith("VX-")
    assert (case_node["case_id"], case_node["risk"]) == (case_id, "HIGH")
    assert nodes[f"Evidence:{evidence_id}"]["label"] == "Evidence · text"
    assert {e["type"] for e in graph["edges"]} == {"PART_OF", "MENTIONS", "HOSTED_ON"}
    assert all(e["case_ids"] == [case_id] for e in graph["edges"])
    assert (graph["truncated"], graph["total_nodes"]) == (False, len(nodes))


def test_a_malicious_verdict_raises_an_identifier_to_high_risk(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    case_id, evidence_id = seed_graph_case(db, ws, "Quiet", DOMAIN, risk="LOW")
    seed_verdict(
        db,
        ws,
        case_id,
        evidence_id,
        indicator=DOMAIN.value,
        source="safe_browsing",
        verdict="malicious",
        status="ok",
    )

    graph = api.get(f"/api/v1/cases/{case_id}/graph").json()

    assert _nodes(graph)[f"Domain:{DOMAIN.value}"]["risk"] == "HIGH"


def test_depth_follows_cases_sharing_real_identifiers_only(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    first, _ = seed_graph_case(db, ws, "First", PHONE, PORTAL, risk="LOW")
    second, _ = seed_graph_case(db, ws, "Second", PHONE, OTHER_DOMAIN, risk="CRITICAL")
    third, _ = seed_graph_case(db, ws, "Third", OTHER_DOMAIN)
    portal_only, _ = seed_graph_case(db, ws, "Same portal", PORTAL)

    def graph_at(depth: int) -> dict[str, Any]:
        return api.get(f"/api/v1/cases/{first}/graph?depth={depth}").json()  # type: ignore[no-any-return]

    def cases_at(depth: int) -> set[str]:
        return {n["case_id"] for n in graph_at(depth)["nodes"] if n["type"] == "Case"}

    assert cases_at(1) == {first}
    assert cases_at(2) == {first, second}
    assert cases_at(3) == {first, second, third}
    assert portal_only not in cases_at(3)
    phone = _nodes(graph_at(2))[f"Phone:{PHONE.value}"]
    assert (phone["cross_case"], phone["case_count"], phone["risk"]) == (True, 2, "CRITICAL")
    portal = _nodes(graph_at(1))["Organization:naukri"]
    assert (portal["cross_case"], portal["case_count"], portal["risk"]) == (False, 2, None)
    assert api.get(f"/api/v1/cases/{first}/graph?depth=4").status_code == 422


def test_neighbourhood_by_depth_for_keys_with_slashes(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    hosted = Relation(src=URL, rel="HOSTED_ON", dst=DOMAIN)
    case_id, evidence_id = seed_graph_case(db, ws, "Job", URL, DOMAIN, PHONE, relations=[hosted])

    near = api.get(f"/api/v1/graph/nodes/URL:{URL.value}/neighbourhood").json()
    wider = api.get(f"/api/v1/graph/nodes/URL:{URL.value}/neighbourhood?depth=2").json()

    assert set(_nodes(near)) == {
        f"URL:{URL.value}",
        f"Domain:{DOMAIN.value}",
        f"Evidence:{evidence_id}",
    }
    assert set(_nodes(wider)) == set(_nodes(near)) | {f"Case:{case_id}", f"Phone:{PHONE.value}"}
    assert api.get("/api/v1/graph/nodes/Phone:+910000000000/neighbourhood").status_code == 404
    too_deep = api.get(f"/api/v1/graph/nodes/Phone:{PHONE.value}/neighbourhood?depth=3")
    assert too_deep.status_code == 422


def test_workspaces_never_see_each_others_graph(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    other_ws = make_user("other@example.com").workspace_id
    other_case, _ = seed_graph_case(db, other_ws, "Theirs", PHONE, URL)
    ws = _signed_in(api, make_user)
    mine, _ = seed_graph_case(db, ws, "Mine", PHONE)

    assert api.get(f"/api/v1/cases/{other_case}/graph").status_code == 404
    assert api.get(f"/api/v1/graph/nodes/URL:{URL.value}/neighbourhood").status_code == 404
    graph = api.get("/api/v1/graph").json()
    assert {n["case_id"] for n in graph["nodes"] if n["type"] == "Case"} == {mine}
    phone = _nodes(graph)[f"Phone:{PHONE.value}"]
    assert (phone["case_count"], phone["cross_case"]) == (1, False)
    mine_graph = api.get(f"/api/v1/cases/{mine}/graph?depth=3").json()
    assert other_case not in {n["case_id"] for n in mine_graph["nodes"]}


def test_the_workspace_graph_is_capped_and_says_so(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    accounts = [
        Entity(type="Account", value=f"a{i}@okaxis", raw=f"a{i}@okaxis")
        for i in range(MAX_VIEW_NODES)
    ]
    case_id, evidence_id = seed_graph_case(db, ws, "Many", *accounts)  # plus case and evidence

    graph = api.get("/api/v1/graph").json()

    assert graph["truncated"] is True
    assert graph["total_nodes"] == MAX_VIEW_NODES + 2
    kept = set(_nodes(graph))
    assert len(kept) == MAX_VIEW_NODES
    assert {f"Case:{case_id}", f"Evidence:{evidence_id}"} <= kept  # cases, then by degree
    assert all(e["source"] in kept and e["target"] in kept for e in graph["edges"])


def test_the_graph_needs_a_session(api: ApiClient) -> None:
    assert api.get("/api/v1/graph").status_code == 401
