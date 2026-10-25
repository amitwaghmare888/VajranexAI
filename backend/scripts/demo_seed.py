"""Build the demo database: accounts, investigated cases, watchlist and notifications.

Everything goes through the real API and investigation worker (in process, offline), exactly as
an investigator would do it in the browser; afterwards the timestamps of each case and watchlist
entry are moved back to their planned time so the dashboard shows three weeks of activity.

The demo database is a separate file under `backend/var/demo/`; the dev database is never
opened. Use `scripts.demo` (`just demo`), not this module directly.
"""

import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import ColumnElement, Connection, DateTime, Engine, Table, select, update
from sqlmodel import Session, SQLModel

from app.core.clock import as_utc
from app.core.config import BACKEND_ROOT, Settings
from app.core.security import PasswordHasher
from app.infra.database import create_db_engine
from app.infra.migrations import ALEMBIC_DIR
from app.main import create_app
from app.orchestrator.contracts import Pipeline
from app.repositories import models  # noqa: F401 - registers the tables
from app.services.seed_service import DemoAccount, SeedService
from scripts.demo_data import WATCHLIST, DemoCase, DemoWatch, demo_cases

DEMO_DIR = BACKEND_ROOT / "var" / "demo"
DEMO_DATABASE_URL = f"sqlite:///{(DEMO_DIR / 'vajranex-demo.db').as_posix()}"
DEMO_UPLOAD_DIR = DEMO_DIR / "uploads"
CSRF_HEADER = "X-CSRF-Token"
POLL_SECONDS = 0.2
# The demo accounts look as if they joined before the first case.
ACCOUNTS_DAYS_AGO = 28
# Notifications of this case are already read; the rest stay unread for the bell.
READ_NOTIFICATION_CASE = "cbi_arrest"


def demo_overrides() -> dict[str, str]:
    """Environment for every demo process: the demo database, fixtures, no LLM, rules backend."""
    return {
        "DATABASE_URL": DEMO_DATABASE_URL,
        "UPLOAD_DIR": str(DEMO_UPLOAD_DIR),
        "USE_FIXTURES": "true",
        "THREAT_INTEL_ENABLED": "true",
        "LLM_ENABLED": "false",
        "DECIDE_BACKEND": "rules",
        "SIGNUP_ENABLED": "false",
    }


@dataclass(frozen=True, slots=True)
class SeededCase:
    spec: DemoCase
    case_id: str
    risk_level: str | None
    run_status: str


def demo_accounts(settings: Settings) -> list[DemoAccount]:
    """Admin, investigator and viewer, with names and passwords from `.env`."""
    return [
        DemoAccount(
            settings.demo_admin_email,
            settings.demo_admin_name,
            settings.demo_admin_password.get_secret_value(),
            "admin",
        ),
        DemoAccount(
            settings.demo_user_email,
            settings.demo_user_name,
            settings.demo_user_password.get_secret_value(),
            "investigator",
        ),
        DemoAccount(
            settings.demo_viewer_email,
            settings.demo_viewer_name,
            settings.demo_viewer_password.get_secret_value(),
            "viewer",
        ),
    ]


def reset_storage(settings: Settings, root: Path = DEMO_DIR) -> None:
    """Delete the demo database and uploads.

    Raises:
        ValueError: the database or upload directory is not under `root`, so it could be the
            dev database; nothing is deleted.
    """
    targets = [
        BACKEND_ROOT.joinpath(path).resolve()
        for path in (settings.database_url.removeprefix("sqlite:///"), str(settings.upload_dir))
    ]
    for target in targets:
        if not target.is_relative_to(root.resolve()):
            raise ValueError(f"Refusing to reset {target}: not under {root}")
    for target in targets:
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)


def _create_schema(engine: Engine) -> None:
    """Tables from the models, stamped at the migration head (a fresh database, so this is
    what `alembic upgrade head` would produce; `test_migrations` keeps the two in step)."""
    SQLModel.metadata.create_all(engine)
    with engine.begin() as connection:
        MigrationContext.configure(connection).stamp(ScriptDirectory(str(ALEMBIC_DIR)), "head")


class _Api:
    """The investigator's browser session: cookies plus the CSRF header on writes."""

    def __init__(self, client: TestClient, email: str, password: str) -> None:
        self._client = client
        self._csrf = str(client.get("/api/v1/auth/csrf").json()["csrf_token"])
        self.post("/api/v1/auth/login", {"email": email, "password": password})

    def get(self, url: str) -> Any:
        response = self._client.get(url)
        response.raise_for_status()
        return response.json()

    def post(self, url: str, body: object | None = None) -> Any:
        response = self._client.post(url, json=body, headers={CSRF_HEADER: self._csrf})
        if response.is_error:
            raise RuntimeError(f"POST {url} -> {response.status_code}: {response.text[:300]}")
        return response.json() if response.content else None


def _investigate(api: _Api, spec: DemoCase, timeout: float) -> SeededCase:
    case = api.post("/api/v1/cases", {"title": spec.title, "description": spec.description})
    for item in spec.evidence:
        api.post(
            f"/api/v1/cases/{case['id']}/evidence",
            {"kind": item.kind, "text": item.text, "source_name": item.source_name},
        )
    run = api.post(f"/api/v1/cases/{case['id']}/investigations")
    deadline = time.monotonic() + timeout
    while run["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
        run = api.get(f"/api/v1/investigations/{run['id']}")
    risk = api.get(f"/api/v1/cases/{case['id']}")["risk_level"]
    return SeededCase(spec, case["id"], risk, run["status"])


def seed_demo(
    settings: Settings,
    *,
    now: datetime | None = None,
    pipeline: Pipeline | None = None,
    root: Path = DEMO_DIR,
    log: Callable[[str], None] = print,
) -> list[SeededCase]:
    """Reset the demo database (which must be under `root`) and fill it; returns the cases in
    creation order. `pipeline` replaces the real one in tests.

    Raises:
        ValidationFailed: a demo password in `.env` is missing or too short.
        RuntimeError: an API call failed.
    """
    now = now or datetime.now(UTC)
    reset_storage(settings, root)
    engine = create_db_engine(settings.database_url)
    _create_schema(engine)
    accounts = demo_accounts(settings)
    with Session(engine) as session:
        SeedService(session, PasswordHasher()).ensure_demo_workspace(
            workspace_name=settings.demo_workspace_name, accounts=accounts
        )
    cases = demo_cases(now)
    timeline: list[DemoCase | DemoWatch] = sorted([*cases, *WATCHLIST], key=lambda e: -e.days_ago)
    seeded: list[SeededCase] = []
    entries: dict[str, DemoWatch] = {}
    investigator = accounts[1]
    with TestClient(create_app(settings, pipeline=pipeline)) as client:
        api = _Api(client, investigator.email, investigator.password)
        for event in timeline:
            if isinstance(event, DemoWatch):
                body = {k: getattr(event, k) for k in ("type", "value", "status", "note")}
                entries[api.post("/api/v1/watchlist", body)["id"]] = event
                log(f"demo: watchlist  {event.type} {event.value}")
                continue
            result = _investigate(api, event, settings.investigation_timeout_seconds)
            seeded.append(result)
            log(f"demo: {result.run_status:<9} {result.risk_level or '-':<8} {event.title}")
    _backdate(engine, now, seeded, entries)
    engine.dispose()
    return seeded


def _shift(conn: Connection, table: Table, where: ColumnElement[bool], delta: timedelta) -> None:
    """Move every timestamp of the matching rows by `delta` (message times stay as written)."""
    columns = [
        c.name for c in table.columns if isinstance(c.type, DateTime) and c.name != "occurred_at"
    ]
    if not columns:
        return
    for row in conn.execute(select(table).where(where)).mappings():
        values = {c: row[c] + delta for c in columns if row[c] is not None}
        conn.execute(update(table).where(table.c.id == row["id"]).values(**values))


def _backdate(
    engine: Engine, now: datetime, cases: list[SeededCase], entries: dict[str, DemoWatch]
) -> None:
    tables = SQLModel.metadata.tables
    with engine.begin() as conn:
        for seeded in cases:
            case_row = conn.execute(
                select(tables["cases"]).where(tables["cases"].c.id == seeded.case_id)
            ).one()
            delta = now - timedelta(days=seeded.spec.days_ago) - as_utc(case_row.created_at)
            _shift_case(conn, seeded.case_id, delta)
            if seeded.spec.key == READ_NOTIFICATION_CASE:
                _mark_read(conn, seeded.case_id)
        for entry_id, watch in entries.items():
            entry = tables["watchlist_entries"]
            created = conn.execute(select(entry.c.created_at).where(entry.c.id == entry_id)).one()
            delta = now - timedelta(days=watch.days_ago) - as_utc(created[0])
            _shift(conn, entry, entry.c.id == entry_id, delta)
            _shift(conn, tables["audit_log"], tables["audit_log"].c.target_id == entry_id, delta)
        joined = now - timedelta(days=ACCOUNTS_DAYS_AGO)
        for name in ("users", "workspaces"):
            conn.execute(update(tables[name]).values(created_at=joined))
        _date_graph_nodes(conn)


def _shift_case(conn: Connection, case_id: str, delta: timedelta) -> None:
    """Move a case and everything recorded about it (runs, events, evidence, tool runs,
    artifacts, claims, graph edges, matches, notifications, audit entries) by `delta`."""
    tables = SQLModel.metadata.tables
    runs, evidence, tool_runs = (
        tables["investigation_runs"],
        tables["evidence"],
        tables["tool_runs"],
    )
    run_ids = set(conn.scalars(select(runs.c.id).where(runs.c.case_id == case_id)))
    evidence_ids = set(conn.scalars(select(evidence.c.id).where(evidence.c.case_id == case_id)))
    tool_run_ids = set(conn.scalars(select(tool_runs.c.id).where(tool_runs.c.case_id == case_id)))
    _shift(conn, tables["cases"], tables["cases"].c.id == case_id, delta)
    for table in tables.values():
        if "case_id" in table.columns and "id" in table.columns:
            _shift(conn, table, table.c.case_id == case_id, delta)
    events, artifacts = tables["investigation_events"], tables["artifacts"]
    notifications, audit = tables["notifications"], tables["audit_log"]
    _shift(conn, events, events.c.run_id.in_(run_ids), delta)
    _shift(conn, artifacts, artifacts.c.tool_run_id.in_(tool_run_ids), delta)
    _shift(conn, notifications, notifications.c.link == f"/cases/{case_id}", delta)
    _shift(conn, audit, audit.c.target_id.in_({case_id} | run_ids | evidence_ids), delta)
    for run_id, report in conn.execute(
        select(runs.c.id, runs.c.report_json).where(runs.c.id.in_(run_ids))
    ):
        if report and report.get("generated_at"):  # the date printed on the report
            generated = datetime.fromisoformat(report["generated_at"]) + delta
            report = {**report, "generated_at": generated.isoformat()}
            conn.execute(update(runs).where(runs.c.id == run_id).values(report_json=report))


def _mark_read(conn: Connection, case_id: str) -> None:
    """The case's notifications were read two hours after they arrived."""
    notifications = SQLModel.metadata.tables["notifications"]
    link = notifications.c.link == f"/cases/{case_id}"
    for row in conn.execute(select(notifications.c.id, notifications.c.created_at).where(link)):
        conn.execute(
            update(notifications)
            .where(notifications.c.id == row.id)
            .values(read_at=row.created_at + timedelta(hours=2))
        )


def _date_graph_nodes(conn: Connection) -> None:
    """A graph node was first seen when the first case mentioning it was."""
    nodes, edges = SQLModel.metadata.tables["kg_nodes"], SQLModel.metadata.tables["kg_edges"]
    first_seen: dict[str, datetime] = {}
    for key, seen in conn.execute(select(edges.c.dst_key, edges.c.updated_at)):
        first_seen[key] = min(seen, first_seen.get(key, seen))
    for key, seen in first_seen.items():
        conn.execute(update(nodes).where(nodes.c.key == key).values(created_at=seen))
