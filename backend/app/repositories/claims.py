"""Claims and their supporting artifacts. A claim without support is rejected (core rule 4)."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlmodel import Session, col, select

from app.core.errors import ValidationFailed
from app.core.schemas import ClaimStatus, Severity, StageId
from app.repositories.artifacts import ArtifactRepository
from app.repositories.base import get_scoped, require_scoped
from app.repositories.models import Case, Claim, ClaimFeedback, ClaimSupport, User


@dataclass(frozen=True, slots=True)
class SupportInput:
    """One artifact backing a claim. `family` is the tool family used for independence."""

    artifact_id: str
    family: str
    weight: float


class ClaimRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._artifacts = ArtifactRepository(session)

    def create(
        self,
        *,
        workspace_id: str,
        case_id: str,
        statement: str,
        status: ClaimStatus,
        severity: Severity,
        confidence: float,
        supports: Sequence[SupportInput],
        stage_id: StageId | None = None,
        mitre_ids: Sequence[str] = (),
        investigation_run_id: str | None = None,
        template_id: str | None = None,
    ) -> Claim:
        """Insert a claim together with its `claim_support` rows in the same flush.

        Raises:
            NotFound: the case is not in this workspace.
            ValidationFailed: no supports, duplicate supports, confidence outside [0, 1], or a
                cited artifact that was not produced within this case.
        """
        require_scoped(self._session, Case, workspace_id, case_id, "Case")
        self._validate(workspace_id, case_id, confidence, supports)
        claim = Claim(
            workspace_id=workspace_id,
            case_id=case_id,
            statement=statement,
            status=status,
            severity=severity,
            confidence=confidence,
            stage_id=stage_id,
            mitre_ids_json=list(mitre_ids),
            investigation_run_id=investigation_run_id,
            template_id=template_id,
        )
        self._session.add(claim)
        self._session.flush()
        self._session.add_all(
            ClaimSupport(
                claim_id=claim.id,
                artifact_id=support.artifact_id,
                family=support.family,
                weight=support.weight,
            )
            for support in supports
        )
        self._session.flush()
        return claim

    def list_for_run(self, workspace_id: str, run_id: str) -> Sequence[Claim]:
        """Claims produced by one investigation run, highest confidence first."""
        query = (
            select(Claim)
            .where(Claim.workspace_id == workspace_id, Claim.investigation_run_id == run_id)
            .order_by(col(Claim.confidence).desc(), col(Claim.id))
        )
        return list(self._session.exec(query))

    def get(self, workspace_id: str, claim_id: str) -> Claim | None:
        """Return the claim, or None if it is not in this workspace."""
        return get_scoped(self._session, Claim, workspace_id, claim_id)

    def list_for_case(self, workspace_id: str, case_id: str) -> Sequence[Claim]:
        """Claims of a case, highest confidence first."""
        query = (
            select(Claim)
            .where(Claim.workspace_id == workspace_id, Claim.case_id == case_id)
            .order_by(col(Claim.confidence).desc(), col(Claim.id))
        )
        return list(self._session.exec(query))

    def supports_for(self, workspace_id: str, claim_id: str) -> Sequence[ClaimSupport]:
        """Support rows of a claim (empty if the claim is not in this workspace)."""
        if self.get(workspace_id, claim_id) is None:
            return []
        query = (
            select(ClaimSupport)
            .where(ClaimSupport.claim_id == claim_id)
            .order_by(col(ClaimSupport.artifact_id))
        )
        return list(self._session.exec(query))

    def add_feedback(
        self, workspace_id: str, claim_id: str, user_id: str, verdict: str
    ) -> ClaimFeedback:
        """Record an investigator's verdict on a claim (flushed, not committed).

        Raises:
            NotFound: the claim is not in this workspace.
        """
        require_scoped(self._session, Claim, workspace_id, claim_id, "Claim")
        feedback = ClaimFeedback(
            workspace_id=workspace_id, claim_id=claim_id, user_id=user_id, verdict=verdict
        )
        self._session.add(feedback)
        self._session.flush()
        return feedback

    def latest_feedback(
        self, workspace_id: str, claim_ids: Sequence[str]
    ) -> dict[str, tuple[ClaimFeedback, str]]:
        """The newest feedback per claim, with the name of the user who gave it."""
        rows = self._session.exec(
            select(ClaimFeedback, User.name)
            .join(User, col(User.id) == col(ClaimFeedback.user_id))
            .where(
                ClaimFeedback.workspace_id == workspace_id,
                col(ClaimFeedback.claim_id).in_(claim_ids),
            )
            .order_by(col(ClaimFeedback.created_at).desc(), col(ClaimFeedback.id).desc())
        )
        latest: dict[str, tuple[ClaimFeedback, str]] = {}
        for feedback, name in rows:
            latest.setdefault(feedback.claim_id, (feedback, name))
        return latest

    def _validate(
        self,
        workspace_id: str,
        case_id: str,
        confidence: float,
        supports: Sequence[SupportInput],
    ) -> None:
        if not supports:
            raise ValidationFailed("A claim needs at least one supporting artifact")
        if not 0.0 <= confidence <= 1.0:
            raise ValidationFailed("Claim confidence must be between 0 and 1")
        cited = [support.artifact_id for support in supports]
        if len(set(cited)) != len(cited):
            raise ValidationFailed("A claim cites the same artifact more than once")
        known = self._artifacts.ids_in_case(workspace_id, case_id, cited)
        if known != set(cited):
            raise ValidationFailed("A claim cites artifacts that do not exist in this case")
