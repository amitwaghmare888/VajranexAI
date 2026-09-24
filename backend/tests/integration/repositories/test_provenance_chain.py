"""Cases, evidence, tool runs and artifacts: the traceable chain and workspace isolation."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.errors import NotFound, ValidationFailed
from app.repositories.artifacts import ArtifactRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Artifact
from app.repositories.tool_runs import ToolRunRepository
from tests.integration.repositories.conftest import (
    EVIDENCE_SHA256,
    WORKSPACE_A,
    WORKSPACE_B,
    Chain,
)


def test_artifact_carries_the_evidence_sha256(chain: Chain) -> None:
    assert chain.artifact.evidence_sha256 == EVIDENCE_SHA256
    assert chain.artifact.payload_json == {"pattern": "kyc_urgency"}


def test_case_level_run_produces_artifact_without_evidence_hash(
    session: Session, chain: Chain
) -> None:
    run = ToolRunRepository(session).start(
        workspace_id=WORKSPACE_A, case_id=chain.case.id, tool="kg_query", tool_version="1"
    )

    artifact = ArtifactRepository(session).create(
        workspace_id=WORKSPACE_A, tool_run_id=run.id, kind="shared_entity", payload={}
    )

    assert artifact.evidence_sha256 is None


def test_other_workspace_sees_nothing(session: Session, chain: Chain) -> None:
    assert CaseRepository(session).get(WORKSPACE_B, chain.case.id) is None
    assert EvidenceRepository(session).get(WORKSPACE_B, chain.evidence.id) is None
    assert EvidenceRepository(session).list_for_case(WORKSPACE_B, chain.case.id) == []
    assert ToolRunRepository(session).get(WORKSPACE_B, chain.run.id) is None
    assert ArtifactRepository(session).get(WORKSPACE_B, chain.artifact.id) is None
    assert ArtifactRepository(session).list_for_run(WORKSPACE_B, chain.run.id) == []
    assert CaseRepository(session).list(WORKSPACE_B).items == []


def test_cannot_attach_to_another_workspace_case(session: Session, chain: Chain) -> None:
    with pytest.raises(NotFound):
        EvidenceRepository(session).create(
            workspace_id=WORKSPACE_B,
            case_id=chain.case.id,
            kind="text",
            source_name="x.txt",
            sha256="b" * 64,
        )
    with pytest.raises(NotFound):
        ToolRunRepository(session).start(
            workspace_id=WORKSPACE_B, case_id=chain.case.id, tool="t", tool_version="1"
        )
    with pytest.raises(NotFound):
        ArtifactRepository(session).create(
            workspace_id=WORKSPACE_B, tool_run_id=chain.run.id, kind="k", payload={}
        )


def test_tool_run_rejects_evidence_from_another_case(session: Session, chain: Chain) -> None:
    other_case = CaseRepository(session).create(workspace_id=WORKSPACE_A, title="Other")

    with pytest.raises(NotFound):
        ToolRunRepository(session).start(
            workspace_id=WORKSPACE_A,
            case_id=other_case.id,
            evidence_id=chain.evidence.id,
            tool="t",
            tool_version="1",
        )


def test_tool_run_lifecycle(session: Session, chain: Chain) -> None:
    runs = ToolRunRepository(session)
    assert chain.run.status == "running"
    assert chain.run.finished_at is None

    finished = runs.finish(WORKSPACE_A, chain.run.id)

    assert finished.status == "succeeded"
    assert finished.finished_at is not None
    with pytest.raises(ValidationFailed):
        runs.finish(WORKSPACE_A, chain.run.id)


def test_failed_tool_run_records_truncated_error(session: Session, chain: Chain) -> None:
    runs = ToolRunRepository(session)
    run = runs.start(workspace_id=WORKSPACE_A, case_id=chain.case.id, tool="vt", tool_version="3")

    failed = runs.fail(WORKSPACE_A, run.id, "ExternalServiceUnavailable " * 100)

    assert failed.status == "failed"
    assert failed.error is not None
    assert len(failed.error) == 1000
    with pytest.raises(NotFound):
        runs.fail(WORKSPACE_B, run.id, "nope")


def test_evidence_listed_in_upload_order(session: Session, chain: Chain) -> None:
    repo = EvidenceRepository(session)
    second = repo.create(
        workspace_id=WORKSPACE_A,
        case_id=chain.case.id,
        kind="url",
        source_name="links.txt",
        sha256="c" * 64,
    )

    listed = repo.list_for_case(WORKSPACE_A, chain.case.id)

    assert [item.id for item in listed] == [chain.evidence.id, second.id]


def test_case_list_paginates_newest_first(session: Session) -> None:
    repo = CaseRepository(session)
    created = [repo.create(workspace_id=WORKSPACE_A, title=f"Case {i}") for i in range(5)]
    # Newest first; equal timestamps (coarse clocks) fall back to id order.
    newest_first = sorted(created, key=lambda case: (case.created_at, case.id), reverse=True)
    expected = [case.id for case in newest_first]

    first = repo.list(WORKSPACE_A, limit=2)
    second = repo.list(WORKSPACE_A, limit=2, cursor=first.next_cursor)
    third = repo.list(WORKSPACE_A, limit=2, cursor=second.next_cursor)

    assert [case.id for case in first.items + second.items + third.items] == expected
    assert third.next_cursor is None


def test_case_list_rejects_foreign_cursor(session: Session, chain: Chain) -> None:
    with pytest.raises(ValidationFailed):
        CaseRepository(session).list(WORKSPACE_B, cursor=chain.case.id)


def test_foreign_keys_are_enforced(session: Session) -> None:
    session.add(
        Artifact(workspace_id=WORKSPACE_A, tool_run_id="missing-run", kind="k", payload_json={})
    )

    with pytest.raises(IntegrityError):
        session.flush()
