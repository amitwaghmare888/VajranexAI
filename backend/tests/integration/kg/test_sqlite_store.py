"""SQLite graph store: idempotent merges, cross-case reuse, workspace isolation, features."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel, func, select

from app.core.schemas import AgentFinding, Entity, Relation
from app.infra.database import create_db_engine
from app.kg.sqlite_store import SqliteGraphStore
from app.kg.store import rows_for_finding
from app.repositories.models import KgEdge, KgNode
from tests.helpers import seed_case


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'kg.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


PHONE = Entity(type="Phone", value="+919876543210", raw="+91 98765 43210")
UPI = Entity(type="Account", value="hr.technova@okaxis", raw="hr.technova@okaxis")
URL = Entity(type="URL", value="https://technova-careers.in/", raw="technova-careers.in")
DOMAIN = Entity(type="Domain", value="technova-careers.in", raw="technova-careers.in")


def _finding(
    evidence_id: str, *entities: Entity, relations: list[Relation] | None = None
) -> AgentFinding:
    return AgentFinding(
        agent="text_agent",
        evidence_id=evidence_id,
        tool_run_ids=[],
        entities=list(entities),
        relations=relations or [],
        signals=[],
        stage_hints=[],
        summary="",
    )


def _count(session: Session, model: type[KgNode] | type[KgEdge]) -> int:
    return session.exec(select(func.count()).select_from(model)).one()


def test_rows_link_evidence_to_case_entities_and_relations() -> None:
    message = Entity(type="Message", value="ev-1", raw="Pasted text")
    finding = _finding(
        "ev-1",
        URL,
        DOMAIN,
        relations=[
            Relation(src=URL, rel="HOSTED_ON", dst=DOMAIN),
            Relation(
                src=message,
                rel="CLAIMS_TO_BE",
                dst=Entity(type="Organization", value="technova", raw="TechNova"),
            ),
        ],
    )

    nodes, edges = rows_for_finding("case-1", finding)

    assert {n.key for n in nodes} == {
        "Case:case-1",
        "Evidence:ev-1",
        "URL:https://technova-careers.in/",
        "Domain:technova-careers.in",
        "Organization:technova",
    }
    assert [(e.src_key, e.rel, e.dst_key) for e in edges] == [
        ("Evidence:ev-1", "PART_OF", "Case:case-1"),
        ("Evidence:ev-1", "MENTIONS", "URL:https://technova-careers.in/"),
        ("Evidence:ev-1", "MENTIONS", "Domain:technova-careers.in"),
        ("URL:https://technova-careers.in/", "HOSTED_ON", "Domain:technova-careers.in"),
        ("Evidence:ev-1", "CLAIMS_TO_BE", "Organization:technova"),
    ]


def test_rerunning_a_case_does_not_duplicate_nodes_or_edges(session: Session) -> None:
    request = seed_case(session, ["x"])
    store = SqliteGraphStore(session)
    nodes, edges = rows_for_finding(request.case_id, _finding("ev-1", PHONE, UPI))

    store.upsert(request.workspace_id, request.case_id, nodes, edges)
    store.upsert(request.workspace_id, request.case_id, nodes, edges)
    session.commit()

    assert _count(session, KgNode) == 4
    assert _count(session, KgEdge) == 3


def test_shared_entities_find_reuse_only_within_the_workspace(session: Session) -> None:
    first = seed_case(session, ["a"])
    second = seed_case(session, ["b"], workspace_id=first.workspace_id)
    foreign = seed_case(session, ["c"])
    store = SqliteGraphStore(session)
    for request, evidence, entities in (
        (first, "ev-1", (PHONE, UPI)),
        (second, "ev-2", (PHONE,)),
        (foreign, "ev-3", (UPI,)),
    ):
        nodes, edges = rows_for_finding(request.case_id, _finding(evidence, *entities))
        store.upsert(request.workspace_id, request.case_id, nodes, edges)

    shared = store.shared_entities(first.workspace_id, first.case_id)

    assert [(s.key, s.other_case_ids) for s in shared] == [
        ("Phone:+919876543210", [second.case_id])
    ]
    assert store.shared_entities(foreign.workspace_id, foreign.case_id) == []


def test_only_real_identifiers_link_cases(session: Session) -> None:
    portal = Entity(type="Organization", value="naukri", raw="Naukri")
    recruiter = Entity(type="Person", value="talent acquisition", raw="Talent Acquisition")
    first = seed_case(session, ["a"])
    second = seed_case(session, ["b"], workspace_id=first.workspace_id)
    store = SqliteGraphStore(session)
    for request, evidence in ((first, "ev-1"), (second, "ev-2")):
        nodes, edges = rows_for_finding(request.case_id, _finding(evidence, portal, recruiter))
        store.upsert(request.workspace_id, request.case_id, nodes, edges)

    assert store.shared_entities(first.workspace_id, first.case_id) == []
    assert store.graph_features(first.workspace_id, first.case_id)["shared_entity_count"] == 0


def test_a_shared_hosting_ip_alone_does_not_link_cases(session: Session) -> None:
    """Two unrelated phishing domains on one shared host (QA-02)."""
    ip = Entity(type="IP", value="203.0.113.45", raw="203.0.113.45")
    other = Entity(type="Domain", value="sbi-kyc-update.in", raw="sbi-kyc-update.in")
    first = seed_case(session, ["a"])
    second = seed_case(session, ["b"], workspace_id=first.workspace_id)
    store = SqliteGraphStore(session)
    for request, evidence, domain in ((first, "ev-1", DOMAIN), (second, "ev-2", other)):
        nodes, edges = rows_for_finding(request.case_id, _finding(evidence, domain, ip))
        store.upsert(request.workspace_id, request.case_id, nodes, edges)

    assert store.shared_entities(first.workspace_id, first.case_id) == []
    assert store.linked_cases(first.workspace_id, {first.case_id}) == set()


def test_graph_features(session: Session) -> None:
    request = seed_case(session, ["x"])
    store = SqliteGraphStore(session)
    finding = _finding(
        "ev-1", PHONE, UPI, URL, DOMAIN, relations=[Relation(src=URL, rel="HOSTED_ON", dst=DOMAIN)]
    )
    nodes, edges = rows_for_finding(request.case_id, finding)
    store.upsert(request.workspace_id, request.case_id, nodes, edges)

    features = store.graph_features(request.workspace_id, request.case_id)

    assert features["count_Phone"] == 1
    assert features["has_payment_identifier"] == 1
    assert features["has_url"] == 1
    assert features["has_sim_event"] == 0
    assert features["evidence_count"] == 1
    assert features["max_degree"] == 2  # URL and Domain: MENTIONS plus HOSTED_ON
