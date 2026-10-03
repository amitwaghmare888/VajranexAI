"""The ingest node verifies evidence hashes and records provenance."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, select

from app.core.errors import ValidationFailed
from app.core.hashing import sha256_bytes
from app.infra.database import create_db_engine
from app.infra.storage import EvidenceStore
from app.orchestrator.contracts import RunRequest
from app.orchestrator.pipeline import InvestigationPipeline, NodeSpec, ingest_node
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import Artifact, ToolRun
from app.repositories.workspaces import WorkspaceRepository

TEXT = "Registration fee 1999 bhejo"


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'p.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _request(session: Session, sha256: str) -> RunRequest:
    workspace = WorkspaceRepository(session).create(name="WS")
    case = CaseRepository(session).create(workspace_id=workspace.id, title="Case")
    EvidenceRepository(session).create(
        workspace_id=workspace.id,
        case_id=case.id,
        kind="text",
        source_name="Pasted text",
        sha256=sha256,
        content_text=TEXT,
        size_bytes=len(TEXT.encode()),
    )
    run = InvestigationRepository(session).create(
        workspace_id=workspace.id, case_id=case.id, requested_by=None
    )
    session.commit()
    return RunRequest(workspace.id, case.id, run.id)


async def _noop_emit(
    node: str, status: str, message: str, *, duration_ms: int | None = None, **_: object
) -> None:
    return None


async def test_ingest_verifies_and_records_a_tool_run_per_evidence(
    engine: Engine, tmp_path: Path
) -> None:
    pipeline = InvestigationPipeline(
        [NodeSpec("ingest", "Verifying", ingest_node(EvidenceStore(tmp_path)))],
        node_timeout_seconds=5,
    )

    with Session(engine) as session:
        request = _request(session, sha256_bytes(TEXT.encode()))
        await pipeline.run(session, request, _noop_emit)  # type: ignore[arg-type]
        run = session.exec(select(ToolRun)).one()
        artifact = session.exec(select(Artifact)).one()

    assert (run.tool, run.status, run.investigation_run_id) == (
        "ingest",
        "succeeded",
        request.run_id,
    )
    assert artifact.kind == "evidence_verified"
    assert artifact.evidence_sha256 == sha256_bytes(TEXT.encode())


async def test_ingest_counts_derived_items_apart_from_added_evidence(
    engine: Engine, tmp_path: Path
) -> None:
    """QA-14: the case said 1 evidence item while the run said "Verified 2 evidence item(s)"."""
    pipeline = InvestigationPipeline(
        [NodeSpec("ingest", "Verifying", ingest_node(EvidenceStore(tmp_path)))],
        node_timeout_seconds=5,
    )
    events: list[str] = []

    async def emit(node: str, status: str, message: str, **_: object) -> None:
        events.append(message)

    with Session(engine) as session:
        request = _request(session, sha256_bytes(TEXT.encode()))
        parent = EvidenceRepository(session).list_for_case(request.workspace_id, request.case_id)[0]
        EvidenceRepository(session).create(
            workspace_id=request.workspace_id,
            case_id=request.case_id,
            kind="text",
            source_name="Message 1",
            sha256=sha256_bytes(TEXT.encode()),
            content_text=TEXT,
            size_bytes=len(TEXT.encode()),
            parent_evidence_id=parent.id,
        )
        session.commit()
        await pipeline.run(session, request, emit)  # type: ignore[arg-type]

    assert "Verified 1 evidence item and 1 derived item against their SHA-256" in events


async def test_tampered_evidence_fails_the_node(engine: Engine, tmp_path: Path) -> None:
    pipeline = InvestigationPipeline(
        [NodeSpec("ingest", "Verifying", ingest_node(EvidenceStore(tmp_path)))],
        node_timeout_seconds=5,
    )
    events: list[tuple[str, str, str]] = []

    async def emit(
        node: str, status: str, message: str, *, duration_ms: int | None = None, **_: object
    ) -> None:
        events.append((node, status, message))

    with Session(engine) as session:
        request = _request(session, "0" * 64)
        with pytest.raises(ValidationFailed):
            await pipeline.run(session, request, emit)  # type: ignore[arg-type]

    assert events[-1][1] == "failed"
    assert "does not match its SHA-256" in events[-1][2]
