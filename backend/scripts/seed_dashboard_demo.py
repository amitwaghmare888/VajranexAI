"""Fill a SCRATCH database with synthetic cases for checking the dashboard visually.

Twelve synthetic cases across the fraud stages, spread over the last 40 days, with evidence,
investigation runs, claims (each supported by a seed artifact) and identifiers shared across
cases. All data is invented; phone numbers, UPI IDs, domains and emails are fictional.

Not part of `just seed` and never run by default. The database URL is a required argument so
it cannot touch the default database by accident; the demo accounts must exist already:

    uv run python -m scripts.seed_dashboard_demo sqlite:///./var/dash/vx.db
"""

import argparse
import sys
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.hashing import sha256_bytes
from app.infra.database import create_db_engine
from app.kg.store import evidence_key
from app.repositories.models import (
    Artifact,
    Case,
    Claim,
    ClaimSupport,
    Evidence,
    InvestigationRun,
    KgEdge,
    KgNode,
    ToolRun,
    User,
)

SEED_TOOL = "dashboard_demo_seed"
PHONE = ("Phone", "+919876543210", "+91 98765 43210")
UPI = ("Account", "hr.technova@okaxis", "hr.technova@okaxis")
DOMAIN = ("Domain", "technova-careers.in", "technova-careers.in")
EMAIL = ("Email", "recruit.technova@gmail.com", "recruit.technova@gmail.com")
PHONE_2 = ("Phone", "+919123456780", "+91 91234 56780")

Identifier = tuple[str, str, str]  # type, normalised value, label as found


class CaseSpec(NamedTuple):
    title: str
    risk: str
    stage: str
    days_ago: float
    evidence_items: int
    confirmed_claims: int
    identifiers: list[Identifier]
    status: str


_ROWS: list[tuple[str, str, str, float, int, int, list[Identifier], str]] = [
    (
        "Fake job offer via WhatsApp, TechNova",
        "CRITICAL",
        "S6_ACCOUNT_TAKEOVER",
        40,
        7,
        3,
        [PHONE, UPI, DOMAIN, EMAIL],
        "open",
    ),
    (
        "KYC update SMS, bank impersonation",
        "HIGH",
        "S4_CREDENTIAL_HARVEST",
        35,
        4,
        2,
        [EMAIL, PHONE_2],
        "open",
    ),
    ("Courier customs call, voice note", "HIGH", "S5_IMPERSONATION", 27, 3, 2, [PHONE], "open"),
    (
        "Part-time task scam, Telegram",
        "MEDIUM",
        "S7_FINANCIAL_EXPLOITATION",
        24,
        5,
        1,
        [UPI],
        "open",
    ),
    ("Lottery prize email", "LOW", "S2_SOCIAL_ENGINEERING", 21, 2, 0, [], "closed"),
    ("Investment group with crypto tips", "HIGH", "S6_ACCOUNT_TAKEOVER", 18, 4, 2, [PHONE], "open"),
    (
        "Electricity bill disconnection SMS",
        "MEDIUM",
        "S3_PHISHING_DELIVERY",
        14,
        2,
        1,
        [DOMAIN],
        "open",
    ),
    (
        "Fake HR interview link, TechNova",
        "CRITICAL",
        "S6_ACCOUNT_TAKEOVER",
        11,
        6,
        3,
        [PHONE, UPI, DOMAIN, EMAIL],
        "open",
    ),
    ("Loan app harassment calls", "HIGH", "S8_MONEY_MOVEMENT", 8, 3, 2, [PHONE_2], "open"),
    (
        "Work-from-home rating task",
        "MEDIUM",
        "S4_CREDENTIAL_HARVEST",
        5,
        3,
        1,
        [PHONE, UPI],
        "open",
    ),
    ("Customer care number from a search ad", "LOW", "S1_INITIAL_CONTACT", 3, 1, 0, [], "open"),
    (
        "Refund via UPI collect request",
        "MEDIUM",
        "S2_SOCIAL_ENGINEERING",
        1,
        2,
        1,
        [DOMAIN],
        "open",
    ),
]
CASES = [CaseSpec(*row) for row in _ROWS]


def _seed_case(session: Session, ws: str, number: int, spec: CaseSpec, now: datetime) -> None:
    title, risk, stage, days, items, confirmed, identifiers, status = spec
    created = now - timedelta(days=days)
    finished = created + timedelta(hours=1)
    case = Case(
        workspace_id=ws,
        reference=f"VX-{now.year}-{100 + number:04d}",
        title=title,
        status=status,
        created_at=created,
        # Cases opened before the period got new evidence recently, so they count as active.
        updated_at=now - timedelta(days=2 + number)
        if days > 30
        else finished + timedelta(hours=number % 5),
        risk_level=risk,
        current_stage=stage,
    )
    session.add(case)
    session.flush()
    evidence = []
    for index in range(items):
        text = f"Synthetic message {index + 1} for {title}."
        item = Evidence(
            workspace_id=ws,
            case_id=case.id,
            kind="text",
            source_name="Pasted text",
            sha256=sha256_bytes(text.encode()),
            content_text=text,
            size_bytes=len(text),
            created_at=created,
        )
        session.add(item)
        evidence.append(item)
    session.flush()
    run = InvestigationRun(
        workspace_id=ws,
        case_id=case.id,
        status="succeeded",
        report_json={"risk_level": risk},
        created_at=created,
        started_at=created,
        finished_at=finished,
    )
    tool_run = ToolRun(
        workspace_id=ws,
        case_id=case.id,
        evidence_id=evidence[0].id,
        tool=SEED_TOOL,
        tool_version="1",
        status="succeeded",
        started_at=created,
        finished_at=finished,
    )
    session.add_all([run, tool_run])
    session.flush()
    artifact = Artifact(
        workspace_id=ws,
        tool_run_id=tool_run.id,
        evidence_sha256=evidence[0].sha256,
        kind="seed_note",
        payload_json={"note": "synthetic dashboard demo data"},
    )
    session.add(artifact)
    session.flush()
    for status_ in ["CONFIRMED"] * confirmed + ["INFERRED"]:
        claim = Claim(
            workspace_id=ws,
            case_id=case.id,
            statement=f"Synthetic {status_.lower()} claim for {title}.",
            status=status_,
            severity=risk,
            confidence=0.9 if status_ == "CONFIRMED" else 0.6,
            stage_id=stage,
            investigation_run_id=run.id,
            created_at=finished,
        )
        session.add(claim)
        session.flush()
        session.add(
            ClaimSupport(claim_id=claim.id, artifact_id=artifact.id, family=SEED_TOOL, weight=1.0)
        )
    for kind, value, _ in identifiers:
        session.add(
            KgEdge(
                workspace_id=ws,
                case_id=case.id,
                src_key=evidence_key(evidence[0].id),
                rel="MENTIONS",
                dst_key=f"{kind}:{value}",
                artifact_id=artifact.id,
                agent=SEED_TOOL,
            )
        )


def main() -> int:
    """Seed the scratch database named on the command line; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("database_url", help="scratch database, e.g. sqlite:///./var/dash/vx.db")
    args = parser.parse_args()
    settings = get_settings()
    engine = create_db_engine(args.database_url)
    now = datetime.now(UTC)
    try:
        with Session(engine) as session:
            user = session.exec(select(User).where(User.email == settings.demo_user_email)).first()
            if user is None:
                print(
                    "seed_dashboard_demo: run `scripts.seed` on this database first",
                    file=sys.stderr,
                )
                return 1
            ws = user.workspace_id
            if session.exec(select(ToolRun).where(ToolRun.tool == SEED_TOOL)).first():
                print("seed_dashboard_demo: already seeded")
                return 0
            for kind, value, label in (PHONE, UPI, DOMAIN, EMAIL, PHONE_2):
                session.add(
                    KgNode(
                        workspace_id=ws, key=f"{kind}:{value}", type=kind, value=value, label=label
                    )
                )
            for number, spec in enumerate(CASES, start=1):
                _seed_case(session, ws, number, spec, now)
            # One investigation still running, for the live investigations card.
            latest = session.exec(
                select(Case).where(Case.workspace_id == ws, Case.title == CASES[-1].title)
            ).one()
            session.add(
                InvestigationRun(
                    workspace_id=ws,
                    case_id=latest.id,
                    status="running",
                    current_node="agents",
                    started_at=now - timedelta(minutes=2),
                )
            )
            session.commit()
    finally:
        engine.dispose()
    print(f"seed_dashboard_demo: {len(CASES)} synthetic cases added")
    return 0


if __name__ == "__main__":
    sys.exit(main())
