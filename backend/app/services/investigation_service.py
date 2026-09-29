"""Investigation use cases: start a run, read runs and the latest report."""

from collections.abc import Sequence
from datetime import timedelta
from typing import Any, Protocol

from sqlmodel import Session

from app.core.errors import DatabaseNotMigrated, NotFound, ValidationFailed
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import InvestigationRun, utcnow
from app.services.auth_service import Principal
from app.services.investigation_worker import RUN_NODE, InvestigationWorker


class MigrationStatus(Protocol):
    """See `app.infra.migrations.MigrationCheck`."""

    def problem(self) -> str | None: ...


class InvestigationService:
    def __init__(
        self,
        session: Session,
        worker: InvestigationWorker,
        migrations: MigrationStatus,
        *,
        stall_seconds: float,
    ) -> None:
        self._session = session
        self._worker = worker
        self._migrations = migrations
        self._stall = timedelta(seconds=stall_seconds)
        self._runs = InvestigationRepository(session)
        self._cases = CaseRepository(session)
        self._evidence = EvidenceRepository(session)

    def start(self, principal: Principal, case_id: str) -> InvestigationRun:
        """Queue an investigation of the case, or return the one already queued or running.

        Raises:
            NotFound: the case is not in the caller's workspace.
            ValidationFailed: the case has no evidence yet.

        A running run with no progress for `stall_seconds` is failed and a new run queued
        (the case page's Retry); any other active run is returned as it is.
            DatabaseNotMigrated: the database is behind the code (the run could not record
                its progress, so it is refused instead of hanging).
        """
        problem = self._migrations.problem()
        if problem is not None:
            raise DatabaseNotMigrated(problem)
        if self._cases.get(principal.workspace_id, case_id) is None:
            raise NotFound("Case not found")
        active = self._runs.active_for_case(principal.workspace_id, case_id)
        if active is not None:
            if not self._stalled(active):
                return active
            self._fail_stalled(active)
        if not self._evidence.list_for_case(principal.workspace_id, case_id):
            raise ValidationFailed("Add evidence before running an investigation")
        run = self._runs.create(
            workspace_id=principal.workspace_id, case_id=case_id, requested_by=principal.user_id
        )
        self._session.commit()
        self._worker.enqueue(run.id)
        return run

    def _stalled(self, run: InvestigationRun) -> bool:
        last = self._runs.last_activity(run) if run.status == "running" else None
        return last is not None and utcnow() - last > self._stall

    def _fail_stalled(self, run: InvestigationRun) -> None:
        message = f"Stalled: no progress for {self._stall.total_seconds():.0f} s; retried"
        self._runs.set_status(run, "failed", error=message)
        self._runs.add_event(run, node=RUN_NODE, status="failed", message=message)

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
