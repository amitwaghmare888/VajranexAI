"""Anomalies: noteworthy observations tied to an artifact that are not (yet) claims."""

from collections.abc import Sequence

from sqlmodel import Session, col, select

from app.core.errors import ValidationFailed
from app.repositories.artifacts import ArtifactRepository
from app.repositories.base import require_scoped
from app.repositories.models import Anomaly, Case


class AnomalyRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._artifacts = ArtifactRepository(session)

    def record(
        self, *, workspace_id: str, case_id: str, description: str, artifact_id: str
    ) -> Anomaly:
        """Insert an anomaly citing one artifact of the same case.

        Raises:
            NotFound: the case is not in this workspace.
            ValidationFailed: the artifact was not produced within this case.
        """
        require_scoped(self._session, Case, workspace_id, case_id, "Case")
        if not self._artifacts.ids_in_case(workspace_id, case_id, [artifact_id]):
            raise ValidationFailed("Anomaly cites an artifact that does not exist in this case")
        anomaly = Anomaly(
            workspace_id=workspace_id,
            case_id=case_id,
            description=description,
            artifact_id=artifact_id,
        )
        self._session.add(anomaly)
        self._session.flush()
        return anomaly

    def list_for_case(self, workspace_id: str, case_id: str) -> Sequence[Anomaly]:
        """Anomalies of a case, oldest first."""
        query = (
            select(Anomaly)
            .where(Anomaly.workspace_id == workspace_id, Anomaly.case_id == case_id)
            .order_by(col(Anomaly.created_at), col(Anomaly.id))
        )
        return list(self._session.exec(query))
