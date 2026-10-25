"""Claims need provenance support; anomalies cite artifacts; the audit log is append-only."""

from datetime import timedelta

import pytest
from sqlmodel import Session

from app.core.errors import NotFound, ValidationFailed
from app.repositories.anomalies import AnomalyRepository
from app.repositories.artifacts import ArtifactRepository
from app.repositories.audit_log import AuditLogRepository
from app.repositories.cases import CaseRepository
from app.repositories.claims import ClaimRepository, SupportInput
from app.repositories.tool_runs import ToolRunRepository
from tests.integration.repositories.conftest import (
    ACTOR_USER_ID,
    WORKSPACE_A,
    WORKSPACE_B,
    Chain,
)


def _create_claim(session: Session, chain: Chain, supports: list[SupportInput]) -> None:
    ClaimRepository(session).create(
        workspace_id=WORKSPACE_A,
        case_id=chain.case.id,
        statement="Message impersonates a bank",
        status="INFERRED",
        severity="HIGH",
        confidence=0.8,
        supports=supports,
    )


def test_claim_is_stored_with_its_support(session: Session, chain: Chain) -> None:
    repo = ClaimRepository(session)
    second_run = ToolRunRepository(session).start(
        workspace_id=WORKSPACE_A,
        case_id=chain.case.id,
        evidence_id=chain.evidence.id,
        tool="url_intel",
        tool_version="1",
    )
    second = ArtifactRepository(session).create(
        workspace_id=WORKSPACE_A, tool_run_id=second_run.id, kind="verdict", payload={}
    )

    claim = repo.create(
        workspace_id=WORKSPACE_A,
        case_id=chain.case.id,
        statement="Link in evidence is known malicious",
        status="CONFIRMED",
        severity="CRITICAL",
        confidence=0.94,
        stage_id="S3_PHISHING_DELIVERY",
        mitre_ids=["T1566.002"],
        supports=[
            SupportInput(artifact_id=chain.artifact.id, family="scam_patterns", weight=0.8),
            SupportInput(artifact_id=second.id, family="url_intel", weight=0.7),
        ],
    )
    session.commit()

    assert repo.get(WORKSPACE_A, claim.id) == claim
    assert claim.mitre_ids_json == ["T1566.002"]
    supports = repo.supports_for(WORKSPACE_A, claim.id)
    assert {s.artifact_id: s.family for s in supports} == {
        chain.artifact.id: "scam_patterns",
        second.id: "url_intel",
    }
    assert [c.id for c in repo.list_for_case(WORKSPACE_A, chain.case.id)] == [claim.id]
    assert repo.get(WORKSPACE_B, claim.id) is None
    assert repo.supports_for(WORKSPACE_B, claim.id) == []


def test_claim_without_support_is_rejected(session: Session, chain: Chain) -> None:
    with pytest.raises(ValidationFailed, match="at least one"):
        _create_claim(session, chain, supports=[])


def test_claim_citing_unknown_artifact_is_rejected(session: Session, chain: Chain) -> None:
    with pytest.raises(ValidationFailed, match="do not exist"):
        _create_claim(session, chain, [SupportInput("invented-artifact", "llm", 0.9)])


def test_claim_citing_artifact_of_another_case_is_rejected(session: Session, chain: Chain) -> None:
    other = CaseRepository(session).create(workspace_id=WORKSPACE_A, title="Other")

    with pytest.raises(ValidationFailed, match="do not exist"):
        ClaimRepository(session).create(
            workspace_id=WORKSPACE_A,
            case_id=other.id,
            statement="s",
            status="INFERRED",
            severity="LOW",
            confidence=0.5,
            supports=[SupportInput(chain.artifact.id, "scam_patterns", 0.5)],
        )


def test_claim_rejects_duplicate_support(session: Session, chain: Chain) -> None:
    support = SupportInput(chain.artifact.id, "scam_patterns", 0.5)

    with pytest.raises(ValidationFailed, match="more than once"):
        _create_claim(session, chain, [support, support])


def test_claim_rejects_confidence_outside_unit_interval(session: Session, chain: Chain) -> None:
    with pytest.raises(ValidationFailed, match="between 0 and 1"):
        ClaimRepository(session).create(
            workspace_id=WORKSPACE_A,
            case_id=chain.case.id,
            statement="s",
            status="INFERRED",
            severity="LOW",
            confidence=1.2,
            supports=[SupportInput(chain.artifact.id, "scam_patterns", 0.5)],
        )


def test_claim_in_foreign_workspace_case_is_not_found(session: Session, chain: Chain) -> None:
    with pytest.raises(NotFound):
        ClaimRepository(session).create(
            workspace_id=WORKSPACE_B,
            case_id=chain.case.id,
            statement="s",
            status="INFERRED",
            severity="LOW",
            confidence=0.5,
            supports=[SupportInput(chain.artifact.id, "scam_patterns", 0.5)],
        )


def test_anomaly_cites_an_artifact_of_the_case(session: Session, chain: Chain) -> None:
    repo = AnomalyRepository(session)

    anomaly = repo.record(
        workspace_id=WORKSPACE_A,
        case_id=chain.case.id,
        description="Sender number differs from the bank's registered number",
        artifact_id=chain.artifact.id,
    )

    assert [a.id for a in repo.list_for_case(WORKSPACE_A, chain.case.id)] == [anomaly.id]
    assert repo.list_for_case(WORKSPACE_B, chain.case.id) == []
    with pytest.raises(ValidationFailed):
        repo.record(
            workspace_id=WORKSPACE_A,
            case_id=chain.case.id,
            description="x",
            artifact_id="invented",
        )


def test_audit_log_records_and_lists_newest_first(session: Session, chain: Chain) -> None:
    repo = AuditLogRepository(session)
    viewed = repo.record(
        action="view",
        target_type="case",
        target_id=chain.case.id,
        workspace_id=WORKSPACE_A,
        actor_user_id=ACTOR_USER_ID,
        ip="203.0.113.7",
    )
    # Back-to-back inserts can share a timestamp (the Windows clock ticks every ~15.6 ms), and the
    # id tie-break is a random UUID, so make the order explicit.
    viewed.created_at -= timedelta(seconds=1)
    session.flush()
    exported = repo.record(
        action="export",
        target_type="case",
        target_id=chain.case.id,
        workspace_id=WORKSPACE_A,
        actor_user_id=ACTOR_USER_ID,
        ip="2001:db8::1",
        detail={"format": "pdf"},
    )
    repo.record(action="login_failed", target_type="user", ip="198.51.100.1")

    entries = repo.list_for_workspace(WORKSPACE_A).items

    assert [e.id for e in entries] == [exported.id, viewed.id]
    assert entries[0].detail_json == {"format": "pdf"}
    assert repo.list_for_workspace(WORKSPACE_B).items == []
    assert not hasattr(repo, "delete")
    assert not hasattr(repo, "update")
