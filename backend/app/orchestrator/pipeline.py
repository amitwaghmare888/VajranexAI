"""The investigation pipeline: a plain async sequence of explicit nodes (see ADR 0003).

    ingest -> agents -> kg_write -> corroborate -> classify_stage -> predict_next -> build_report

Each node gets the session and the run state, records its tool runs and artifacts, and returns
a one-line message for the live timeline. The pipeline commits after every node and before any
slow external call, because SQLite allows one writer at a time and two runs share it.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import structlog
from sqlmodel import Session

from app.core.errors import ValidationFailed
from app.core.hashing import sha256_bytes
from app.core.schemas import AgentFinding, EvidenceItem
from app.core.text import plural
from app.infra.storage import EvidenceStore
from app.orchestrator.contracts import Emit, FollowUp, RunRequest
from app.orchestrator.provenance import Provenance
from app.repositories.evidence import EvidenceRepository
from app.repositories.workspaces import WorkspaceRepository

logger = structlog.get_logger(__name__)

INGEST_TOOL_VERSION = "1"
OFFLINE_LIMITATION = (
    "Offline mode was on for this workspace: no threat-intelligence lookups or LLM calls were "
    "made; only local analysis and threat-intelligence answers already cached were used."
)


# A short message (never identifiers or file names) and optional done/total counts.
Progress = Callable[[str, int | None, int | None], Awaitable[None]]


async def _no_progress(message: str, done: int | None = None, total: int | None = None) -> None:
    return None


@dataclass
class RunState:
    """Everything the nodes pass along. Nodes append; nothing is read back from the database."""

    request: RunRequest
    evidence: list[EvidenceItem] = field(default_factory=list)
    findings: list[AgentFinding] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)  # node outputs added by later steps
    # False when the workspace is in offline mode (set by ingest): no external calls this run.
    allow_external: bool = True
    # Sub-progress of the running node: a short message and optional done/total counts. Set
    # by the pipeline for each node; the message must never hold identifiers or file names.
    progress: Progress = _no_progress
    # Structured data a node leaves for its final event (the stage, for the live track).
    event_data: dict[str, Any] | None = None


Node = Callable[[Session, RunState, Provenance], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class NodeSpec:
    name: str
    label: str  # shown in the timeline while the node runs
    run: Node


class InvestigationPipeline:
    """Runs `nodes` in order with a per-node deadline. A failing node fails the run."""

    def __init__(
        self,
        nodes: list[NodeSpec],
        *,
        node_timeout_seconds: float,
        follow_up: Callable[[dict[str, Any]], FollowUp] | None = None,
    ) -> None:
        self._nodes = nodes
        self._node_timeout = node_timeout_seconds
        self._follow_up = follow_up

    def follow_up(self, report: dict[str, Any]) -> FollowUp | None:
        """The narrative job when the report says its LLM narrative is pending."""
        if self._follow_up is None or not report.get("narrative_pending"):
            return None
        return self._follow_up(report)

    @property
    def node_names(self) -> list[str]:
        return [node.name for node in self._nodes]

    async def run(self, session: Session, request: RunRequest, emit: Emit) -> dict[str, Any]:
        state = RunState(request=request)
        provenance = Provenance(session, request)
        for node in self._nodes:
            await emit(node.name, "started", node.label)
            started = time.monotonic()
            state.progress = _progress_of(node.name, emit)
            state.event_data = None
            try:
                async with asyncio.timeout(self._node_timeout):
                    message = await node.run(session, state, provenance)
                session.commit()
            except TimeoutError:
                session.rollback()
                await emit(
                    node.name,
                    "failed",
                    f"Timed out after {self._node_timeout:.0f} s",
                    duration_ms=elapsed_ms(started),
                )
                raise
            except Exception as exc:
                session.rollback()
                logger.exception("pipeline_node_failed", node=node.name, run_id=request.run_id)
                await emit(
                    node.name, "failed", _failure_message(exc), duration_ms=elapsed_ms(started)
                )
                raise
            await emit(
                node.name,
                "succeeded",
                message,
                duration_ms=elapsed_ms(started),
                data=state.event_data,
            )
        report: dict[str, Any] = state.extras.get("report", {})
        return report


def _progress_of(node: str, emit: Emit) -> Progress:
    async def progress(message: str, done: int | None = None, total: int | None = None) -> None:
        counts = {"done": done, "total": total} if total is not None else None
        await emit(node, "progress", message, data=counts)

    return progress


def elapsed_ms(started: float) -> int:
    """Milliseconds since `started` (a `time.monotonic()` reading)."""
    return round((time.monotonic() - started) * 1000)


def _failure_message(exc: Exception) -> str:
    """Domain errors carry safe, human messages; anything else only shows its type."""
    if isinstance(exc, ValidationFailed):
        return exc.detail
    return f"Failed ({type(exc).__name__})"


def ingest_node(store: EvidenceStore) -> Node:
    """Load the case's evidence and verify each item still matches its stored SHA-256: the raw
    bytes of an uploaded file, or the UTF-8 bytes of pasted and derived text."""

    async def ingest(session: Session, state: RunState, prov: Provenance) -> str:
        workspace = WorkspaceRepository(session).get(state.request.workspace_id)
        if workspace is not None and workspace.offline_mode:
            state.allow_external = False
            state.limitations.append(OFFLINE_LIMITATION)
        rows = EvidenceRepository(session).list_for_case(
            state.request.workspace_id, state.request.case_id
        )
        for row in rows:
            run = prov.start("ingest", INGEST_TOOL_VERSION, evidence_id=row.id)
            raw = (
                store.read(row.storage_path)
                if row.storage_path
                else (row.content_text or "").encode("utf-8")
            )
            actual = sha256_bytes(raw)
            if actual != row.sha256:
                prov.fail(run, "SHA-256 mismatch")
                raise ValidationFailed(f"Evidence {row.id} does not match its SHA-256")
            payload = {"sha256": actual, "size_bytes": row.size_bytes, "kind": row.kind}
            prov.artifact(run, "evidence_verified", payload)
            prov.finish(run)
            state.evidence.append(
                EvidenceItem(
                    id=row.id,
                    case_id=row.case_id,
                    kind=row.kind,  # type: ignore[arg-type]  # validated on intake
                    sha256=row.sha256,
                    source_name=row.source_name,
                    storage_path=row.storage_path,
                    text=row.content_text,
                    parent_id=row.parent_evidence_id,
                    origin=row.meta_json.get("origin"),
                )
            )
        if not state.evidence:
            raise ValidationFailed("The case has no evidence")
        derived = sum(1 for item in state.evidence if item.parent_id)
        # Derived items (chat messages, OCR text) are counted apart from the evidence added.
        added = plural(len(state.evidence) - derived, "evidence item")
        extra = f" and {plural(derived, 'derived item')}" if derived else ""
        return f"Verified {added}{extra} against their SHA-256"

    return ingest
