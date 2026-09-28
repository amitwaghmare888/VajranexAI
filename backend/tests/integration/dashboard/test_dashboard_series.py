"""Dashboard ranges: exact KPI values, deltas and sparkline series against a fixed clock, range
scoping of the stage chart and identifiers, and the Cases list filters the dashboard links to.

Timeline (days before now): A created 40 (open, S6, updated 1), B created 10 (open, S6),
C created 3 (closed, S2), D created 2.5 (open, no stage). Runs: A finished 35 (CRITICAL,
2 confirmed) and 5 (LOW, 1 confirmed); B finished 8 (HIGH, 3 confirmed). A phone is in A, B
and C (a link from day 10), a domain in B and D (a link from day 2.5).
"""

from datetime import datetime, timedelta
from urllib.parse import quote

from sqlmodel import Session

from app.repositories.models import Case, Claim, InvestigationRun, KgEdge, KgNode
from tests.conftest import FakeClock
from tests.integration.conftest import ApiClient, UserFactory

PHONE = "Phone:+919876543210"
DOMAIN = "Domain:technova-careers.in"


def _case(db: Session, ws: str, ref: str, created: datetime, **fields: object) -> Case:
    case = Case(
        workspace_id=ws,
        reference=ref,
        title=ref,
        created_at=created,
        updated_at=fields.pop("updated_at", created),
        **fields,
    )
    db.add(case)
    db.flush()
    return case


def _run(db: Session, case: Case, finished: datetime, risk: str, confirmed: int) -> None:
    run = InvestigationRun(
        workspace_id=case.workspace_id,
        case_id=case.id,
        status="succeeded",
        report_json={"risk_level": risk},
        finished_at=finished,
    )
    db.add(run)
    db.flush()
    for status in ["CONFIRMED"] * confirmed + ["INFERRED"]:
        db.add(
            Claim(
                workspace_id=case.workspace_id,
                case_id=case.id,
                statement="s",
                status=status,
                severity="HIGH",
                confidence=0.9,
                investigation_run_id=run.id,
            )
        )


def _mention(db: Session, case: Case, key: str) -> None:
    db.add(
        KgEdge(
            workspace_id=case.workspace_id,
            case_id=case.id,
            src_key="m",
            rel="MENTIONS",
            dst_key=key,
        )
    )


def _seed(db: Session, ws: str, other_ws: str, now: datetime) -> dict[str, Case]:
    def ago(days: float) -> datetime:
        return now - timedelta(days=days)

    a = _case(db, ws, "A", ago(40), current_stage="S6_ACCOUNT_TAKEOVER", updated_at=ago(1))
    b = _case(db, ws, "B", ago(10), current_stage="S6_ACCOUNT_TAKEOVER")
    c = _case(db, ws, "C", ago(3), current_stage="S2_SOCIAL_ENGINEERING", status="closed")
    d = _case(db, ws, "D", ago(2.5))
    foreign = _case(db, other_ws, "X", ago(1), current_stage="S6_ACCOUNT_TAKEOVER")
    _run(db, a, ago(35), "CRITICAL", 2)
    _run(db, a, ago(5), "LOW", 1)
    _run(db, b, ago(8), "HIGH", 3)
    _run(db, foreign, ago(1), "CRITICAL", 4)
    db.add(InvestigationRun(workspace_id=ws, case_id=c.id, status="failed"))
    for node_ws in (ws, other_ws):
        db.add(
            KgNode(
                workspace_id=node_ws,
                key=PHONE,
                type="Phone",
                value="+919876543210",
                label="+91 98765 43210",
            )
        )
        db.add(
            KgNode(
                workspace_id=node_ws,
                key=DOMAIN,
                type="Domain",
                value="technova-careers.in",
                label="technova-careers.in",
            )
        )
    for case in (a, b, c, foreign):
        _mention(db, case, PHONE)
    for case in (b, d):
        _mention(db, case, DOMAIN)
    _mention(db, a, "Email:only@example.com")
    db.commit()
    return {"A": a, "B": b, "C": c, "D": d}


def _setup(
    api: ApiClient, make_user: UserFactory, db: Session, clock: FakeClock
) -> dict[str, Case]:
    user = make_user("asha@example.com")
    other = make_user("ravi@example.com")
    api.login("asha@example.com")
    return _seed(db, user.workspace_id, other.workspace_id, clock.now)


def test_30_days_values_deltas_and_daily_series(
    api: ApiClient, make_user: UserFactory, db: Session, clock: FakeClock
) -> None:
    _setup(api, make_user, db, clock)

    body = api.get("/api/v1/dashboard/summary").json()

    assert body["period"] == "30d"
    assert body["period_days"] == 30
    assert body["open_cases"] == {
        "value": 3,
        "previous": 1,
        "delta": 2,
        "series": [1] * 19 + [2] * 8 + [3] * 3,
    }
    assert body["high_risk_cases"] == {
        "value": 1,
        "previous": 1,
        "delta": 0,
        "series": [1] * 21 + [2] * 3 + [1] * 6,
    }
    assert body["confirmed_claims"] == {
        "value": 4,
        "previous": 2,
        "delta": 2,
        "series": [2] * 21 + [5] * 3 + [4] * 6,
    }
    assert body["cross_case_links"] == {
        "value": 2,
        "previous": 0,
        "delta": 2,
        "series": [0] * 19 + [1] * 8 + [2] * 3,
    }
    assert body["total_cases"] == 4
    assert body["cases_per_stage"] == {"S6_ACCOUNT_TAKEOVER": 2, "S2_SOCIAL_ENGINEERING": 1}
    assert body["reused_identifiers"] == [
        {
            "key": PHONE,
            "type": "Phone",
            "safe_value": "+91 98••• ••210",
            "value": "+91 98765 43210",
            "case_count": 3,
        },
        {
            "key": DOMAIN,
            "type": "Domain",
            "safe_value": "technova-careers[.]in",
            "value": "technova-careers.in",
            "case_count": 2,
        },
    ]


def test_7_days_scopes_stages_and_identifiers_to_active_cases(
    api: ApiClient, make_user: UserFactory, db: Session, clock: FakeClock
) -> None:
    _setup(api, make_user, db, clock)

    body = api.get("/api/v1/dashboard/summary?range=7d").json()

    assert body["period_days"] == 7
    assert body["open_cases"] == {
        "value": 3,
        "previous": 2,
        "delta": 1,
        "series": [2, 2, 2, 2, 3, 3, 3],
    }
    # B was last updated 10 days ago, so it is outside the period.
    assert body["cases_per_stage"] == {"S6_ACCOUNT_TAKEOVER": 1, "S2_SOCIAL_ENGINEERING": 1}
    assert [(i["key"], i["case_count"]) for i in body["reused_identifiers"]] == [(PHONE, 2)]


def test_90_days_buckets_every_3_days(
    api: ApiClient, make_user: UserFactory, db: Session, clock: FakeClock
) -> None:
    _setup(api, make_user, db, clock)

    body = api.get("/api/v1/dashboard/summary?range=90d").json()

    # Points at 87, 84, ... 3, 0 days ago: A counts from day 40, B from 10, D from 2.5.
    assert body["open_cases"]["series"] == [0] * 16 + [1] * 10 + [2] * 3 + [3]
    assert body["open_cases"]["previous"] == 0
    assert body["open_cases"]["delta"] == 3


def test_an_unknown_range_is_rejected(api: ApiClient, make_user: UserFactory) -> None:
    make_user("asha@example.com")
    api.login("asha@example.com")

    assert api.get("/api/v1/dashboard/summary?range=1y").status_code == 422


def test_cases_filter_by_stage_and_by_identifier(
    api: ApiClient, make_user: UserFactory, db: Session, clock: FakeClock
) -> None:
    cases = _setup(api, make_user, db, clock)

    def refs(query: str) -> set[str]:
        return {c["reference"] for c in api.get(f"/api/v1/cases?{query}").json()["items"]}

    assert refs("stage=S6_ACCOUNT_TAKEOVER") == {"A", "B"}
    assert refs(f"entity={quote(DOMAIN)}") == {"B", "D"}
    assert refs(f"entity={quote(PHONE)}&stage=S2_SOCIAL_ENGINEERING") == {"C"}
    assert refs("entity=Phone:unknown") == set()
    assert api.get("/api/v1/cases?stage=S9").status_code == 422
    assert set(cases) == {"A", "B", "C", "D"}
