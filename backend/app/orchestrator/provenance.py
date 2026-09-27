"""Provenance recording for one investigation run: tool runs and their artifacts (core rule 3)."""

from typing import Any

from sqlmodel import Session

from app.orchestrator.contracts import RunRequest
from app.repositories.artifacts import ArtifactRepository
from app.repositories.models import Artifact, ToolRun
from app.repositories.tool_runs import ToolRunRepository


class Provenance:
    """Binds the tool-run and artifact repositories to one run's workspace, case and run id."""

    def __init__(self, session: Session, request: RunRequest) -> None:
        self._request = request
        self._runs = ToolRunRepository(session)
        self._artifacts = ArtifactRepository(session)

    def start(
        self,
        tool: str,
        version: str,
        *,
        evidence_id: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> ToolRun:
        return self._runs.start(
            workspace_id=self._request.workspace_id,
            case_id=self._request.case_id,
            tool=tool,
            tool_version=version,
            evidence_id=evidence_id,
            params=params,
            investigation_run_id=self._request.run_id,
        )

    def artifact(
        self, run: ToolRun, kind: str, payload: dict[str, Any], span: str | None = None
    ) -> Artifact:
        """Store one output of `run`; it is stamped with the SHA-256 of the run's evidence."""
        return self._artifacts.create(
            workspace_id=self._request.workspace_id,
            tool_run_id=run.id,
            kind=kind,
            payload=payload,
            span_text=span,
        )

    def finish(self, run: ToolRun, meta: dict[str, Any] | None = None) -> None:
        self._runs.finish(self._request.workspace_id, run.id, meta)

    def fail(self, run: ToolRun, error: str, meta: dict[str, Any] | None = None) -> None:
        self._runs.fail(self._request.workspace_id, run.id, error, meta)
