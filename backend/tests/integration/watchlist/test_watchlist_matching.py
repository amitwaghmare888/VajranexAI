"""Watchlist matching in the pipeline: a `watchlist` family claim, match rows and notifications
for every active member, once per case (a re-run records the match but does not notify again)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel, select

from app.core.security import PasswordHasher
from app.infra.database import create_db_engine
from app.repositories.claims import ClaimRepository
from app.repositories.models import Notification, WatchlistMatch
from app.repositories.users import UserRepository
from app.repositories.watchlist import WatchlistRepository
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import _new_run, run_pipeline

MESSAGE = "Job confirmed. Call HR on +91 98765 43210 today to complete joining."


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'w.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


def _members(session: Session, workspace_id: str) -> list[str]:
    users = UserRepository(session)
    hashed = PasswordHasher().hash("correct horse battery")
    ids = [
        users.create(
            workspace_id=workspace_id,
            email=f"{name}@example.com",
            name=name,
            password_hash=hashed,
            role="investigator",
        ).id
        for name in ("asha", "ravi")
    ]
    session.commit()
    return ids


async def test_a_watchlisted_phone_gives_a_claim_a_match_and_one_notification_each(
    session: Session,
) -> None:
    request = seed_case(session, [MESSAGE])
    members = _members(session, request.workspace_id)
    WatchlistRepository(session).create(
        workspace_id=request.workspace_id,
        entity_key="Phone:+919876543210",
        entity_type="Phone",
        value="+919876543210",
        status="malicious",
        note="Seen in the TechNova job scam",
        created_by=members[0],
    )
    session.commit()

    report = await run_pipeline(session, request)
    await run_pipeline(session, _new_run(session, request))  # a re-run of the same case

    claims = ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
    [claim] = [c for c in claims if c.template_id == "watchlist_match"]
    assert claim.statement == "Phone +91 98765 43210 is on the watchlist as malicious"
    assert (claim.status, claim.severity, claim.confidence) == ("INFERRED", "HIGH", 0.85)
    [support] = ClaimRepository(session).supports_for(request.workspace_id, claim.id)
    assert support.family == "watchlist"
    assert any("watchlisted identifier" in action for action in report["recommended_actions"])
    assert len(session.exec(select(WatchlistMatch)).all()) == 2  # one per run
    notifications = session.exec(select(Notification)).all()
    assert sorted(n.user_id for n in notifications) == sorted(members)  # not again on re-run
    assert notifications[0].title == "Watchlist match: Phone +91 98••• ••210 (malicious)"
    assert notifications[0].link == f"/cases/{request.case_id}"
    assert "Seen in" not in notifications[0].title + notifications[0].body  # notes stay private


async def test_no_watchlist_entry_means_no_lookup_and_no_claim(session: Session) -> None:
    request = seed_case(session, [MESSAGE])

    await run_pipeline(session, request)

    claims = ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
    assert all(c.template_id != "watchlist_match" for c in claims)
    assert session.exec(select(Notification)).all() == []
