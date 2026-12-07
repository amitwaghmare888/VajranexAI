"""Fast, idempotent schema and demo-data bootstrap for serverless and empty databases."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256

import structlog
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect
from sqlmodel import Session, SQLModel, select

from app.core.config import Settings
from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, PasswordHasher
from app.infra.migrations import ALEMBIC_DIR, MigrationCheck
from app.repositories import models  # noqa: F401 - registers SQLModel metadata
from app.repositories.models import (
    Case,
    Claim,
    Evidence,
    InvestigationRun,
    KgEdge,
    KgNode,
    WatchlistEntry,
    Workspace,
)
from app.services.seed_service import DemoAccount, SeedService

logger = structlog.get_logger(__name__)

_DEMO_CASES: tuple[
    tuple[str, str, str, str, str, float, tuple[tuple[str, str, str, str], ...]], ...
] = (
    (
        "VX-2026-0019",
        "TechNova offer letter deposit demand",
        "Victim asked to transfer a refundable laptop deposit via UPI before onboarding.",
        "CRITICAL",
        "S7_FINANCIAL_EXPLOITATION",
        0.2,
        (
            ("Account", "Account:hr.technova@okaxis", "hr.technova@okaxis", "hr.technova@okaxis"),
            ("Phone", "Phone:+919876543210", "+919876543210", "+91 98*** **210"),
        ),
    ),
    (
        "VX-2026-0018",
        "MSEDCL power disconnection SMS lure",
        "Urgent evening SMS threatening meter cut without Rs 12 verification collect approval.",
        "CRITICAL",
        "S7_FINANCIAL_EXPLOITATION",
        0.5,
        (("Account", "Account:billdesk.verify@ybl", "billdesk.verify@ybl", "billdesk.verify@ybl"),),
    ),
    (
        "VX-2026-0017",
        "Corporate PAN KYC spoof portal",
        "SMS link directing commercial banking users to harvest netbanking OTPs.",
        "HIGH",
        "S4_CREDENTIAL_HARVEST",
        1.2,
        (("Domain", "Domain:hdfckycupdate.co", "hdfckycupdate.co", "hdfckycupdate[.]co"),),
    ),
    (
        "VX-2026-0016",
        "Remote data analyst joining fee trap",
        "WhatsApp HR coordinator requesting portal registration payment from applicants.",
        "HIGH",
        "S7_FINANCIAL_EXPLOITATION",
        3.4,
        (("Account", "Account:hr.technova@okaxis", "hr.technova@okaxis", "hr.technova@okaxis"),),
    ),
    (
        "VX-2026-0015",
        "FedEx customs parcel clearance threat",
        "Caller posing as customs enforcement demanding escrow settlement on video call.",
        "HIGH",
        "S5_IMPERSONATION",
        6.1,
        (("Phone", "Phone:+919876543210", "+919876543210", "+91 98*** **210"),),
    ),
    (
        "VX-2026-0014",
        "UPI cashback collect pin diversion",
        "Repeat collector handle routing rapid small-ticket mule sweeps across wallets.",
        "CRITICAL",
        "S8_MONEY_MOVEMENT",
        9.5,
        (("Account", "Account:billdesk.verify@ybl", "billdesk.verify@ybl", "billdesk.verify@ybl"),),
    ),
    (
        "VX-2026-0013",
        "University internship fee phishing page",
        "Targeted WhatsApp broadcast distributing fake offer letters and fee portal.",
        "HIGH",
        "S3_PHISHING_DELIVERY",
        12.0,
        (("Account", "Account:hr.technova@okaxis", "hr.technova@okaxis", "hr.technova@okaxis"),),
    ),
    (
        "VX-2026-0012",
        "SIM swap OTP hijacking incident",
        "Unauthorized eSIM migration followed by midnight banking beneficiary additions.",
        "CRITICAL",
        "S6_ACCOUNT_TAKEOVER",
        16.0,
        (("Domain", "Domain:hdfckycupdate.co", "hdfckycupdate.co", "hdfckycupdate[.]co"),),
    ),
    (
        "VX-2026-0011",
        "Telegram prepaid review task chain",
        "Small initial payouts followed by high-value locked merchant recharge tasks.",
        "HIGH",
        "S2_SOCIAL_ENGINEERING",
        21.0,
        (("Phone", "Phone:+919876543210", "+919876543210", "+91 98*** **210"),),
    ),
    (
        "VX-2026-0010",
        "Fake corporate HR cold outreach",
        "Initial WhatsApp recruitment greeting sent across multiple fresher batches.",
        "MEDIUM",
        "S1_INITIAL_CONTACT",
        26.0,
        (("Account", "Account:hr.technova@okaxis", "hr.technova@okaxis", "hr.technova@okaxis"),),
    ),
)


def bootstrap_database(engine: Engine, settings: Settings) -> None:
    """Create missing schema tables and populate an initial demo workspace if empty."""
    if MigrationCheck(engine).problem() is not None:
        tables = set(inspect(engine).get_table_names())
        if "workspaces" not in tables:
            SQLModel.metadata.create_all(engine)
            with engine.begin() as connection:
                MigrationContext.configure(connection).stamp(
                    ScriptDirectory(str(ALEMBIC_DIR)), "head"
                )
            logger.info("bootstrap_schema_created")

    with Session(engine) as session:
        if session.exec(select(Workspace)).first() is not None:
            return
        _seed_initial_workspace(session, settings)
        session.commit()
        logger.info("bootstrap_demo_seeded", workspace=settings.demo_workspace_name)


def _seed_initial_workspace(session: Session, settings: Settings) -> None:
    accounts = _valid_demo_accounts(settings)
    if accounts:
        SeedService(session, PasswordHasher()).ensure_demo_workspace(
            workspace_name=settings.demo_workspace_name,
            accounts=accounts,
        )
        workspace = session.exec(select(Workspace)).first()
    else:
        workspace = Workspace(name=settings.demo_workspace_name)
        session.add(workspace)
        session.flush()

    if workspace is None:
        return

    now = datetime.now(UTC)
    nodes: dict[str, KgNode] = {}
    for ref, title, desc, risk, stage, days_ago, indicators in _DEMO_CASES:
        ts = now - timedelta(days=days_ago)
        case = Case(
            workspace_id=workspace.id,
            reference=ref,
            title=title,
            description=desc,
            status="open",
            created_at=ts - timedelta(hours=4),
            updated_at=ts,
            risk_level=risk,
            current_stage=stage,
            current_stage_confidence=0.89 if risk == "CRITICAL" else 0.78,
            linked_case_count=max(1, len(indicators)),
        )
        session.add(case)
        session.flush()

        ev_text = f"{title}: {desc} Indicators: {', '.join(val for _, _, val, _ in indicators)}"
        evidence = Evidence(
            workspace_id=workspace.id,
            case_id=case.id,
            kind="text",
            source_name="Initial complaint",
            sha256=sha256(ev_text.encode("utf-8")).hexdigest(),
            content_text=ev_text,
            size_bytes=len(ev_text.encode("utf-8")),
            created_at=ts - timedelta(hours=3),
        )
        session.add(evidence)

        run = InvestigationRun(
            workspace_id=workspace.id,
            case_id=case.id,
            status="succeeded",
            current_node="report",
            report_json={"risk_level": risk, "current_stage": stage},
            created_at=ts - timedelta(hours=2),
            started_at=ts - timedelta(hours=2),
            finished_at=ts - timedelta(minutes=5),
        )
        session.add(run)
        session.flush()

        session.add(
            Claim(
                workspace_id=workspace.id,
                case_id=case.id,
                investigation_run_id=run.id,
                statement=f"Corroborated fraud indicator linked to {title.lower()}.",
                status="CONFIRMED",
                severity=risk,
                confidence=0.91 if risk == "CRITICAL" else 0.82,
                stage_id=stage,
                created_at=ts - timedelta(minutes=10),
            )
        )

        case_key = f"Case:{ref}"
        if case_key not in nodes:
            case_node = KgNode(
                workspace_id=workspace.id,
                key=case_key,
                type="Case",
                value=case.id,
                label=ref,
                created_at=ts,
            )
            nodes[case_key] = case_node
            session.add(case_node)

        for entity_type, entity_key, value, label in indicators:
            if entity_key not in nodes:
                node = KgNode(
                    workspace_id=workspace.id,
                    key=entity_key,
                    type=entity_type,
                    value=value,
                    label=label,
                    created_at=ts,
                )
                nodes[entity_key] = node
                session.add(node)
            session.add(
                KgEdge(
                    workspace_id=workspace.id,
                    case_id=case.id,
                    src_key=case_key,
                    rel="MENTIONS",
                    dst_key=entity_key,
                    agent="bootstrap",
                    updated_at=ts,
                )
            )

    watchlist_items = (
        ("Account:hr.technova@okaxis", "Account", "hr.technova@okaxis", "malicious"),
        ("Account:billdesk.verify@ybl", "Account", "billdesk.verify@ybl", "malicious"),
        ("Domain:hdfckycupdate.co", "Domain", "hdfckycupdate.co", "suspicious"),
    )
    for key, etype, value, status in watchlist_items:
        session.add(
            WatchlistEntry(
                workspace_id=workspace.id,
                entity_key=key,
                entity_type=etype,
                value=value,
                status=status,
                note="Flagged across multi-case correlation cluster.",
                created_at=now - timedelta(days=5),
                updated_at=now - timedelta(days=1),
            )
        )


def _valid_demo_accounts(settings: Settings) -> list[DemoAccount]:
    candidates = [
        DemoAccount(
            email=settings.demo_admin_email,
            name=settings.demo_admin_name,
            password=settings.demo_admin_password.get_secret_value(),
            role="admin",
        ),
        DemoAccount(
            email=settings.demo_user_email,
            name=settings.demo_user_name,
            password=settings.demo_user_password.get_secret_value(),
            role="investigator",
        ),
    ]
    return [
        acc for acc in candidates if PASSWORD_MIN_LENGTH <= len(acc.password) <= PASSWORD_MAX_LENGTH
    ]
