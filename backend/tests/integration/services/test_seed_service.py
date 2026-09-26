"""`just seed`: demo workspace with an admin and an investigator, idempotent."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel, select

from app.core.errors import ValidationFailed
from app.core.security import PasswordHasher
from app.infra.database import create_db_engine
from app.repositories.models import User, Workspace
from app.services.seed_service import DemoAccount, SeedService

ACCOUNTS = [
    DemoAccount("Admin@Vajranex.example", "Demo Admin", "admin-password-1", "admin"),
    DemoAccount(
        "investigator@vajranex.example", "Demo Investigator", "user-password-1", "investigator"
    ),
]


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'seed.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


def test_seed_creates_one_workspace_with_both_accounts(session: Session) -> None:
    hasher = PasswordHasher()

    outcomes = SeedService(session, hasher).ensure_demo_workspace(
        workspace_name="Demo Workspace", accounts=ACCOUNTS
    )

    assert [(o.email, o.role, o.status) for o in outcomes] == [
        ("admin@vajranex.example", "admin", "created"),
        ("investigator@vajranex.example", "investigator", "created"),
    ]
    users = session.exec(select(User)).all()
    assert len({u.workspace_id for u in users}) == 1
    assert session.exec(select(Workspace)).one().name == "Demo Workspace"
    admin = next(u for u in users if u.role == "admin")
    assert hasher.verify(admin.password_hash, "admin-password-1")


def test_seed_is_idempotent_and_never_resets_passwords(session: Session) -> None:
    service = SeedService(session, PasswordHasher())
    service.ensure_demo_workspace(workspace_name="Demo Workspace", accounts=ACCOUNTS[:1])
    original_hash = session.exec(select(User)).one().password_hash

    changed = [DemoAccount(a.email, a.name, "a-new-password-9", a.role) for a in ACCOUNTS]
    outcomes = service.ensure_demo_workspace(workspace_name="Demo Workspace", accounts=changed)

    assert [o.status for o in outcomes] == ["exists", "created"]
    assert len(session.exec(select(Workspace)).all()) == 1
    admin = session.exec(select(User).where(User.role == "admin")).one()
    assert admin.password_hash == original_hash


def test_seed_requires_policy_compliant_passwords(session: Session) -> None:
    weak = [DemoAccount("admin@vajranex.example", "Admin", "", "admin")]

    with pytest.raises(ValidationFailed, match=r"set it in \.env"):
        SeedService(session, PasswordHasher()).ensure_demo_workspace(
            workspace_name="Demo Workspace", accounts=weak
        )
    assert session.exec(select(User)).all() == []
