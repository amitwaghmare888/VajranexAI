"""A fresh SQLite provenance database per test, with a small seeded chain."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from app.repositories import models  # noqa: F401 - registers the tables
from app.repositories.artifacts import ArtifactRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Artifact, Case, Evidence, ToolRun, User, Workspace
from app.repositories.tool_runs import ToolRunRepository

WORKSPACE_A = "ws-a"
WORKSPACE_B = "ws-b"
ACTOR_USER_ID = "user-1"
EVIDENCE_SHA256 = "a" * 64


@dataclass(frozen=True)
class Chain:
    """Case -> evidence -> tool run -> artifact, all in WORKSPACE_A."""

    case: Case
    evidence: Evidence
    run: ToolRun
    artifact: Artifact


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'provenance.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db_session:
        # Workspace and user rows the provenance rows reference (foreign keys are enforced).
        db_session.add(Workspace(id=WORKSPACE_A, name="Workspace A"))
        db_session.add(Workspace(id=WORKSPACE_B, name="Workspace B"))
        db_session.flush()
        db_session.add(
            User(
                id=ACTOR_USER_ID,
                workspace_id=WORKSPACE_A,
                email="actor@example.com",
                name="Actor",
                password_hash="not-a-real-hash",
                role="investigator",
            )
        )
        db_session.commit()
        yield db_session
    engine.dispose()


@pytest.fixture
def chain(session: Session) -> Chain:
    case = CaseRepository(session).create(workspace_id=WORKSPACE_A, title="Fake job offer")
    evidence = EvidenceRepository(session).create(
        workspace_id=WORKSPACE_A,
        case_id=case.id,
        kind="chat",
        source_name="whatsapp.txt",
        sha256=EVIDENCE_SHA256,
    )
    run = ToolRunRepository(session).start(
        workspace_id=WORKSPACE_A,
        case_id=case.id,
        evidence_id=evidence.id,
        tool="scam_patterns",
        tool_version="0.1.0",
    )
    artifact = ArtifactRepository(session).create(
        workspace_id=WORKSPACE_A,
        tool_run_id=run.id,
        kind="pattern_hit",
        payload={"pattern": "kyc_urgency"},
        span_text="KYC pending hai",
    )
    session.commit()
    return Chain(case=case, evidence=evidence, run=run, artifact=artifact)
