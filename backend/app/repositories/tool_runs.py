"""Tool runs: one row per tool invocation, so every artifact can name the tool that made it."""

from typing import Any

from sqlmodel import Session

from app.core.errors import NotFound, ValidationFailed
from app.repositories.base import get_scoped, require_scoped
from app.repositories.models import (
    ERROR_MAX_LENGTH,
    Case,
    Evidence,
    ToolRun,
    ToolRunStatus,
    utcnow,
)


class ToolRunRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def start(
        self,
        *,
        workspace_id: str,
        case_id: str,
        tool: str,
        tool_version: str,
        evidence_id: str | None = None,
        params: dict[str, Any] | None = None,
        investigation_run_id: str | None = None,
    ) -> ToolRun:
        """Record that a tool started. `evidence_id` is None only for case-level runs.

        Raises:
            NotFound: the case, or the evidence within that case, is not in this workspace.
        """
        require_scoped(self._session, Case, workspace_id, case_id, "Case")
        if evidence_id is not None:
            evidence = get_scoped(self._session, Evidence, workspace_id, evidence_id)
            if evidence is None or evidence.case_id != case_id:
                raise NotFound("Evidence not found")
        run = ToolRun(
            workspace_id=workspace_id,
            case_id=case_id,
            evidence_id=evidence_id,
            tool=tool,
            tool_version=tool_version,
            params_json=params or {},
            investigation_run_id=investigation_run_id,
        )
        self._session.add(run)
        self._session.flush()
        return run

    def get(self, workspace_id: str, run_id: str) -> ToolRun | None:
        """Return the tool run, or None if it is not in this workspace."""
        return get_scoped(self._session, ToolRun, workspace_id, run_id)

    def finish(self, workspace_id: str, run_id: str, meta: dict[str, Any] | None = None) -> ToolRun:
        """Mark a running tool run as succeeded, storing outcome `meta` (model, latency...).

        Raises:
            NotFound: the run is not in this workspace.
            ValidationFailed: the run has already finished or failed.
        """
        return self._close(workspace_id, run_id, status="succeeded", error=None, meta=meta)

    def fail(
        self, workspace_id: str, run_id: str, error: str, meta: dict[str, Any] | None = None
    ) -> ToolRun:
        """Mark a running tool run as failed; `error` is truncated to the column size.

        The error must not contain secrets or raw evidence text. Raises like `finish`.
        """
        return self._close(
            workspace_id, run_id, status="failed", error=error[:ERROR_MAX_LENGTH], meta=meta
        )

    def _close(
        self,
        workspace_id: str,
        run_id: str,
        *,
        status: ToolRunStatus,
        error: str | None,
        meta: dict[str, Any] | None,
    ) -> ToolRun:
        run = require_scoped(self._session, ToolRun, workspace_id, run_id, "Tool run")
        if run.status != "running":
            raise ValidationFailed(f"Tool run is already {run.status}")
        run.status = status
        run.error = error
        run.finished_at = utcnow()
        if meta:
            run.meta_json = dict(meta)
        self._session.add(run)
        self._session.flush()
        return run
