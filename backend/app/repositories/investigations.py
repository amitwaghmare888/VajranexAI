"""Investigation runs and their progress events."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, col, func, select

from app.repositories.base import get_scoped
from app.repositories.models import (
    ERROR_MAX_LENGTH,
    InvestigationEvent,
    InvestigationRun,
    RunStatus,
    utcnow,
)

ACTIVE_STATUSES: tuple[RunStatus, ...] = ("queued", "running")
MESSAGE_MAX_LENGTH = 500


class InvestigationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self, *, workspace_id: str, case_id: str, requested_by: str | None
    ) -> InvestigationRun:
        run = InvestigationRun(
            workspace_id=workspace_id, case_id=case_id, requested_by=requested_by
        )
        self._session.add(run)
        self._session.flush()
        return run

    def get(self, workspace_id: str, run_id: str) -> InvestigationRun | None:
        return get_scoped(self._session, InvestigationRun, workspace_id, run_id)

    def get_any(self, run_id: str) -> InvestigationRun | None:
        """Unscoped lookup for the worker, which acts for whichever workspace queued the run."""
        return self._session.get(InvestigationRun, run_id)

    def list_for_case(
        self, workspace_id: str, case_id: str, *, limit: int = 20
    ) -> Sequence[InvestigationRun]:
        """Runs of a case, newest first."""
        query = (
            select(InvestigationRun)
            .where(
                InvestigationRun.workspace_id == workspace_id,
                InvestigationRun.case_id == case_id,
            )
            .order_by(col(InvestigationRun.created_at).desc(), col(InvestigationRun.id).desc())
            .limit(limit)
        )
        return list(self._session.exec(query))

    def active_for_case(self, workspace_id: str, case_id: str) -> InvestigationRun | None:
        """The queued or running run of a case, if any."""
        query = select(InvestigationRun).where(
            InvestigationRun.workspace_id == workspace_id,
            InvestigationRun.case_id == case_id,
            col(InvestigationRun.status).in_(ACTIVE_STATUSES),
        )
        return self._session.exec(query).first()

    def all_active(self) -> Sequence[InvestigationRun]:
        """Queued or running runs of every workspace (startup recovery)."""
        query = select(InvestigationRun).where(col(InvestigationRun.status).in_(ACTIVE_STATUSES))
        return list(self._session.exec(query))

    def set_status(
        self,
        run: InvestigationRun,
        status: RunStatus,
        *,
        error: str | None = None,
        report: dict[str, Any] | None = None,
    ) -> None:
        """Move a run to `status`, stamping start or finish times."""
        run.status = status
        if status == "running":
            run.started_at = utcnow()
        if status in ("succeeded", "failed"):
            run.finished_at = utcnow()
            run.current_node = None
        if error is not None:
            run.error = error[:ERROR_MAX_LENGTH]
        if report is not None:
            run.report_json = report
        self._session.add(run)
        self._session.flush()

    def add_event(
        self,
        run: InvestigationRun,
        *,
        node: str,
        status: str,
        message: str,
        duration_ms: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> InvestigationEvent:
        """Append the next event of a run (`seq` counts from 1) and track its current node.

        `duration_ms` is set on a node's (or the run's) final event; `data` holds structured
        extras (progress counts, the stage)."""
        last = self._session.exec(
            select(func.max(InvestigationEvent.seq)).where(InvestigationEvent.run_id == run.id)
        ).one()
        event = InvestigationEvent(
            run_id=run.id,
            seq=(last or 0) + 1,
            node=node,
            status=status,
            message=message[:MESSAGE_MAX_LENGTH],
            duration_ms=duration_ms,
            data_json=data,
        )
        if node != "run" and status == "started":
            run.current_node = node
            self._session.add(run)
        self._session.add(event)
        self._session.flush()
        return event

    def last_activity(self, run: InvestigationRun) -> datetime | None:
        """When the run last showed progress: its latest event, else when it started."""
        latest = self._session.exec(
            select(func.max(InvestigationEvent.created_at)).where(
                InvestigationEvent.run_id == run.id
            )
        ).one()
        return _aware(latest or run.started_at)

    def events_after(self, run_id: str, after_seq: int = 0) -> Sequence[InvestigationEvent]:
        query = (
            select(InvestigationEvent)
            .where(InvestigationEvent.run_id == run_id, InvestigationEvent.seq > after_seq)
            .order_by(col(InvestigationEvent.seq))
        )
        return list(self._session.exec(query))

    def pending_narratives(self) -> Sequence[InvestigationRun]:
        """Runs whose narrative follow-up was still running (startup recovery)."""
        query = select(InvestigationRun).where(InvestigationRun.narrative_status == "pending")
        return list(self._session.exec(query))

    def finish_narrative(self, run: InvestigationRun, report: dict[str, Any] | None) -> None:
        """Store the report with its narrative, or, without one, clear the pending flag."""
        run.narrative_status = "done" if report is not None else "failed"
        run.report_json = (
            report if report is not None else {**run.report_json, "narrative_pending": False}
        )
        self._session.add(run)
        self._session.flush()

    def latest_succeeded(self, workspace_id: str, case_id: str) -> InvestigationRun | None:
        query = (
            select(InvestigationRun)
            .where(
                InvestigationRun.workspace_id == workspace_id,
                InvestigationRun.case_id == case_id,
                InvestigationRun.status == "succeeded",
            )
            .order_by(col(InvestigationRun.finished_at).desc())
        )
        return self._session.exec(query).first()


def _aware(value: datetime | None) -> datetime | None:
    """SQLite hands timestamps back without a zone; they are stored in UTC."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=UTC)
