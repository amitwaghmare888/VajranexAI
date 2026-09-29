"""Entity profile API: cases, seen times, roles, verdicts, related claims, excerpts, isolation."""

from sqlmodel import Session, select

from app.core.schemas import Relation
from app.repositories.models import KgEdge
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.graph.seed import (
    DOMAIN,
    PHONE,
    URL,
    seed_claims,
    seed_graph_case,
    seed_verdict,
)


def _signed_in(api: ApiClient, make_user: UserFactory) -> str:
    workspace_id = make_user("asha@example.com").workspace_id
    api.login("asha@example.com")
    return workspace_id


def test_a_phone_profile_lists_cases_claims_and_evidence_excerpts(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    first, _ = seed_graph_case(db, ws, "Job offer", PHONE, risk="HIGH")
    second, second_evidence = seed_graph_case(db, ws, "Task scam", PHONE, DOMAIN, risk="LOW")
    mention = db.exec(
        select(KgEdge.artifact_id).where(
            KgEdge.case_id == second, KgEdge.dst_key == f"Phone:{PHONE.value}"
        )
    ).one()
    other_evidence = seed_verdict_id(db, ws, second, second_evidence)
    assert mention is not None
    seed_claims(
        db,
        ws,
        second,
        [
            ("Phone +91 98765 43210 also appears in 1 other case(s)", other_evidence),
            ("Message requests a payment or fee", mention),
            ("Domain technova-careers.in is new", other_evidence),
        ],
    )

    body = api.get(f"/api/v1/entities/Phone:{PHONE.value}").json()

    assert body["node"]["label"] == "+91 98••• ••210"
    assert (body["node"]["case_count"], body["node"]["cross_case"]) == (2, True)
    assert body["node"]["risk"] == "HIGH"
    assert {c["id"] for c in body["cases"]} == {first, second}
    assert all(c["reference"].startswith("VX-") for c in body["cases"])
    assert body["first_seen"] <= body["last_seen"]
    assert body["roles"] == ["Contact number"]
    # One rests on the phone's extraction artifact, one names it; the domain claim does neither.
    assert sorted(c["statement"] for c in body["claims"]) == [
        "Message requests a payment or fee",
        "Phone +91 98765 43210 also appears in 1 other case(s)",
    ]
    assert len(body["evidence"]) == 2
    excerpt = body["evidence"][0]["excerpt"]
    start, end = excerpt["highlight_start"], excerpt["highlight_end"]
    assert excerpt["text"][start:end] == PHONE.raw
    assert len(body["evidence"][0]["evidence_sha256"]) == 64
    assert body["verdicts"] == []


def seed_verdict_id(db: Session, ws: str, case_id: str, evidence_id: str) -> str:
    return seed_verdict(
        db,
        ws,
        case_id,
        evidence_id,
        indicator=DOMAIN.value,
        source="virustotal",
        verdict="clean",
        status="ok",
        score=0.0,
    )


def test_a_link_profile_has_roles_and_every_verdict_newest_first(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    ws = _signed_in(api, make_user)
    hosted = Relation(src=URL, rel="HOSTED_ON", dst=DOMAIN)
    case_id, evidence_id = seed_graph_case(db, ws, "Job", URL, DOMAIN, relations=[hosted])
    for source, verdict in (
        ("urlhaus", "unknown"),
        ("virustotal", "suspicious"),
        ("safe_browsing", "malicious"),
    ):
        seed_verdict(
            db,
            ws,
            case_id,
            evidence_id,
            indicator=URL.value,
            source=source,
            verdict=verdict,
            status="ok",
            score=0.9,
        )

    url = api.get(f"/api/v1/entities/URL:{URL.value}").json()
    domain = api.get(f"/api/v1/entities/Domain:{DOMAIN.value}").json()

    assert url["roles"] == ["Link"]
    assert domain["roles"] == ["Link domain", "Hosting domain"]
    assert [(v["source"], v["verdict"]) for v in url["verdicts"]] == [
        ("Google Safe Browsing", "malicious"),
        ("VirusTotal", "suspicious"),
    ]
    assert url["verdicts"][0]["case_id"] == case_id
    assert url["node"]["risk"] == "HIGH"


def test_profiles_are_workspace_scoped(api: ApiClient, make_user: UserFactory, db: Session) -> None:
    other = make_user("other@example.com").workspace_id
    seed_graph_case(db, other, "Theirs", PHONE, URL)
    ws = _signed_in(api, make_user)
    seed_graph_case(db, ws, "Mine", PHONE)

    assert api.get(f"/api/v1/entities/URL:{URL.value}").status_code == 404
    mine = api.get(f"/api/v1/entities/Phone:{PHONE.value}").json()
    assert [c["title"] for c in mine["cases"]] == ["Mine"]
    assert api.get("/api/v1/entities/Phone:+910000000000").status_code == 404
