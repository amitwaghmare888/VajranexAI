"""`just demo`: the seeded demo database (offline, real pipeline) and `just demo-check` on it."""

from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.clock import as_utc
from app.core.config import Settings
from app.infra.database import create_db_engine
from app.main import create_app
from app.repositories.models import (
    Case,
    InvestigationRun,
    Notification,
    User,
    WatchlistEntry,
    WatchlistMatch,
)
from scripts.demo_check import run_checks
from scripts.demo_data import WATCHLIST
from scripts.demo_seed import SeededCase, reset_storage, seed_demo
from tests.conftest import TEST_JWT_SECRET

PASSWORD = "demo password 1"
NOW = datetime(2026, 10, 26, 9, 30, tzinfo=UTC)


def _settings(root: Path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=f"sqlite:///{(root / 'demo.db').as_posix()}",
        upload_dir=root / "uploads",
        jwt_secret=TEST_JWT_SECRET,
        llm_enabled=False,
        decide_backend="rules",
        use_fixtures=True,
        threat_intel_enabled=True,
        demo_admin_password=PASSWORD,
        demo_user_password=PASSWORD,
        demo_viewer_password=PASSWORD,
    )


@pytest.fixture(scope="module")
def demo(tmp_path_factory: pytest.TempPathFactory) -> tuple[Settings, list[SeededCase]]:
    root = tmp_path_factory.mktemp("demo")
    settings = _settings(root)
    return settings, seed_demo(settings, now=NOW, root=root, log=lambda _: None)


@pytest.fixture
def session(demo: tuple[Settings, list[SeededCase]]) -> Iterator[Session]:
    engine = create_db_engine(demo[0].database_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_every_demo_case_is_investigated_with_its_expected_risk(
    demo: tuple[Settings, list[SeededCase]], session: Session
) -> None:
    _, seeded = demo
    assert len(seeded) == 11
    assert {s.spec.title: (s.run_status, s.risk_level) for s in seeded} == {
        s.spec.title: ("succeeded", s.spec.expected_risk) for s in seeded
    }
    assert {s.spec.title for s in seeded if s.spec.genuine} == {
        "Infoplus interview invite",
        "HDFC debit alert",
    }
    assert all(s.risk_level == "LOW" for s in seeded if s.spec.genuine)
    runs = session.exec(select(InvestigationRun)).all()
    assert Counter(r.status for r in runs) == {"succeeded": 11}
    roles = sorted(u.role for u in session.exec(select(User)))
    assert roles == ["admin", "investigator", "viewer"]


def test_cases_are_spread_over_the_last_three_weeks(session: Session) -> None:
    created = sorted(as_utc(c.created_at) for c in session.exec(select(Case)))
    assert NOW - timedelta(days=21) <= created[0] <= NOW - timedelta(days=19)
    assert NOW - timedelta(days=1) <= created[-1] <= NOW
    assert len({c.date() for c in created}) == 11  # one case per day at most
    for run in session.exec(select(InvestigationRun)):
        assert run.finished_at is not None
        assert (
            timedelta(0) <= as_utc(run.finished_at) - as_utc(run.created_at) < timedelta(minutes=5)
        )


def test_watchlist_matches_only_cases_created_after_the_entry(session: Session) -> None:
    entries = {e.id: e for e in session.exec(select(WatchlistEntry))}
    assert len(entries) == len(WATCHLIST)
    cases = {c.id: c for c in session.exec(select(Case))}
    matched = {
        (entries[m.entry_id].entity_key, cases[m.case_id].title)
        for m in session.exec(select(WatchlistMatch))
    }
    assert matched == {
        ("Account:verify.cbi@ybl", "CBI digital arrest call (Hindi)"),
        ("Phone:+919876543210", "TechNova security deposit"),
        ("Domain:jaldi-cash.top", "Instant loan processing fee"),
    }
    for match in session.exec(select(WatchlistMatch)):
        assert as_utc(entries[match.entry_id].created_at) < as_utc(match.created_at)
    notifications = session.exec(select(Notification)).all()
    assert len(notifications) == 3 * 3  # three matches, three members each
    assert sum(n.read_at is None for n in notifications) == 6  # the oldest match is read


def test_reset_refuses_a_database_outside_the_demo_folder(tmp_path: Path) -> None:
    settings = _settings(tmp_path / "elsewhere")
    database = tmp_path / "elsewhere" / "demo.db"
    database.parent.mkdir()
    database.write_bytes(b"dev data")

    with pytest.raises(ValueError, match="Refusing to reset"):
        reset_storage(settings, root=tmp_path / "demo")
    assert database.read_bytes() == b"dev data"


def test_demo_check_passes_on_the_seed_and_names_a_wrong_risk(
    demo: tuple[Settings, list[SeededCase]], session: Session
) -> None:
    settings, seeded = demo
    with TestClient(create_app(settings)) as client:
        results = run_checks(client, settings.demo_user_email, PASSWORD)
        assert [r.name for r in results if not r.ok] == []
        assert len(results) == 2 + len(seeded) + 7

        crypto = session.exec(select(Case).where(Case.title == "Crypto trading returns")).one()
        crypto.risk_level = "LOW"
        session.add(crypto)
        session.commit()
        failed = [r for r in run_checks(client, settings.demo_user_email, PASSWORD) if not r.ok]

    crypto.risk_level = "HIGH"
    session.add(crypto)
    session.commit()
    assert [(r.name, r.detail) for r in failed] == [
        ("Case investigated: Crypto trading returns", "risk LOW (expected HIGH)")
    ]


def test_demo_check_stops_at_a_failed_sign_in(demo: tuple[Settings, list[SeededCase]]) -> None:
    settings, _ = demo
    with TestClient(create_app(settings)) as client:
        results = run_checks(client, settings.demo_user_email, "wrong password!")
    assert [(r.name, r.ok) for r in results] == [
        ("App is up", True),
        ("Investigator signs in", False),
    ]
