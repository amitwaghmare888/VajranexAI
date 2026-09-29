"""Artifacts: tool outputs, stamped with the SHA-256 of the evidence the tool read."""

from collections.abc import Iterable, Sequence
from typing import Any

from sqlmodel import Session, col, select

from app.repositories.base import get_scoped, require_scoped
from app.repositories.models import Artifact, Evidence, ToolRun


class ArtifactRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        workspace_id: str,
        tool_run_id: str,
        kind: str,
        payload: dict[str, Any],
        span_text: str | None = None,
    ) -> Artifact:
        """Store a tool output; `evidence_sha256` is copied from the run's evidence row.

        Raises:
            NotFound: the tool run is not in this workspace.
        """
        run = require_scoped(self._session, ToolRun, workspace_id, tool_run_id, "Tool run")
        evidence_sha256 = None
        if run.evidence_id is not None:
            evidence = require_scoped(
                self._session, Evidence, workspace_id, run.evidence_id, "Evidence"
            )
            evidence_sha256 = evidence.sha256
        artifact = Artifact(
            workspace_id=workspace_id,
            tool_run_id=tool_run_id,
            evidence_sha256=evidence_sha256,
            kind=kind,
            payload_json=payload,
            span_text=span_text,
        )
        self._session.add(artifact)
        self._session.flush()
        return artifact

    def get(self, workspace_id: str, artifact_id: str) -> Artifact | None:
        """Return the artifact, or None if it is not in this workspace."""
        return get_scoped(self._session, Artifact, workspace_id, artifact_id)

    def list_for_run(self, workspace_id: str, tool_run_id: str) -> Sequence[Artifact]:
        """Artifacts produced by one tool run, oldest first."""
        query = (
            select(Artifact)
            .where(Artifact.workspace_id == workspace_id, Artifact.tool_run_id == tool_run_id)
            .order_by(col(Artifact.created_at), col(Artifact.id))
        )
        return list(self._session.exec(query))

    def ids_in_case(self, workspace_id: str, case_id: str, artifact_ids: Sequence[str]) -> set[str]:
        """Return the subset of `artifact_ids` produced by tool runs of this case and workspace."""
        if not artifact_ids:
            return set()
        query = (
            select(Artifact.id)
            .join(ToolRun, col(ToolRun.id) == col(Artifact.tool_run_id))
            .where(
                Artifact.workspace_id == workspace_id,
                ToolRun.case_id == case_id,
                col(Artifact.id).in_(artifact_ids),
            )
        )
        return set(self._session.exec(query))

    def ti_verdicts(self, workspace_id: str, indicators: Iterable[str]) -> Sequence[Artifact]:
        """Threat-intelligence answers (`ti_verdict` artifacts) about these URLs, domains or IPs,
        oldest first. The indicator is the artifact's span."""
        values = set(indicators)
        if not values:
            return []
        query = (
            select(Artifact)
            .where(
                Artifact.workspace_id == workspace_id,
                Artifact.kind == "ti_verdict",
                col(Artifact.span_text).in_(values),
            )
            .order_by(col(Artifact.created_at), col(Artifact.id))
        )
        return list(self._session.exec(query))
