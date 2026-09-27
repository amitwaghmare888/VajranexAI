"""Investigation use cases: start a run, read runs and the latest report."""

from collections.abc import Sequence
from typing import Any

from sqlmodel import Session

from app.core.errors import NotFound, ValidationFailed
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import InvestigationRun
from app.services.auth_service import Principal
from app.services.investigation_worker import InvestigationWorker


class InvestigationService:
    def __init__(self, session: Session, worker: InvestigationWorker) -> None:
        self._session = session
        self._worker = worker
        self._runs = InvestigationRepository(session)
        self._cases = CaseRepository(session)
        self._evidence = EvidenceRepository(session)

    def start(self, principal: Principal, case_id: str) -> InvestigationRun:
        """Queue an investigation of the case, or return the one already queued or running.

        Raises:
            NotFound: the case is not in the caller's workspace.
            ValidationFailed: the case has no evidence yet.
        """
        if self._cases.get(principal.workspace_id, case_id) is None:
            raise NotFound("Case not found")
        active = self._runs.active_for_case(principal.workspace_id, case_id)
        if active is not None:
            return active
        if not self._evidence.list_for_case(principal.workspace_id, case_id):
            raise ValidationFailed("Add evidence before running an investigation")
        run = self._runs.create(
            workspace_id=principal.workspace_id, case_id=case_id, requested_by=principal.user_id
        )
        self._session.commit()
        self._worker.enqueue(run.id)
        return run

    def get(self, workspace_id: str, run_id: str) -> InvestigationRun:
        """Raises `NotFound` for unknown runs and other workspaces' runs."""
        run = self._runs.get(workspace_id, run_id)
        if run is None:
            raise NotFound("Investigation not found")
        return run

    def list_for_case(self, workspace_id: str, case_id: str) -> Sequence[InvestigationRun]:
        """Runs of a case, newest first. Raises `NotFound` for unknown or foreign cases."""
        if self._cases.get(workspace_id, case_id) is None:
            raise NotFound("Case not found")
        return self._runs.list_for_case(workspace_id, case_id)

    def latest_report(self, workspace_id: str, case_id: str) -> dict[str, Any]:
        """The report of the latest succeeded run.

        Raises:
            NotFound: unknown case, or no run has succeeded yet.
        """
        if self._cases.get(workspace_id, case_id) is None:
            raise NotFound("Case not found")
        run = self._runs.latest_succeeded(workspace_id, case_id)
        if run is None or not run.report_json:
            raise NotFound("No report yet. Run an investigation first.")
        return run.report_json
