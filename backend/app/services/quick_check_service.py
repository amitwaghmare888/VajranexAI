"""Quick Check: rate one pasted message or link with the investigation pipeline, without a case.

The pipeline runs unchanged (the same agents, corroboration, stage classifier and predictor as an
investigation) on a throwaway in-memory database holding a copy of what an investigation reads
from the workspace (see `app.repositories.scratch`). The scratch database is dropped after the
answer, so no case, evidence, claim, graph row, watchlist match or notification is stored. LLM and
threat-intelligence calls keep their cache and budgets in the main database, as in an
investigation. The only row written is an audit entry without the text.
"""

from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

from sqlmodel import Session

from app.core.errors import ExternalServiceUnavailable, RateLimited, ValidationFailed
from app.core.hashing import sha256_bytes
from app.core.normalize import canonical_url, safe_label
from app.core.schemas import CaseReport
from app.infra.database import create_scratch_engine
from app.orchestrator.contracts import EventStatus, Pipeline, RunRequest
from app.repositories.audit_log import AuditLogRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.scratch import copy_workspace_context
from app.repositories.watchlist import WatchlistRepository
from app.services.auth_service import AttemptLimiter, Principal

InputKind = Literal["text", "url"]
EMPTY_MESSAGE = "Paste a message or a link to check."
TIMEOUT_MESSAGE = "The check took too long. Try again in a moment."


@dataclass(frozen=True, slots=True)
class WatchlistHit:
    """A watchlisted identifier in the checked text, masked or defanged for display."""

    entity_type: str
    safe_value: str
    status: str


@dataclass(frozen=True, slots=True)
class QuickCheckResult:
    input_kind: InputKind
    report: CaseReport
    watchlist: list[WatchlistHit]


def single_url(text: str) -> str | None:
    """The canonical URL when the whole input is one link (scheme optional, defanged forms
    accepted), else None: text that merely contains a link is a message, and its text agent
    finds the link."""
    value = text.strip()
    if not value or any(ch.isspace() for ch in value):
        return None
    url = canonical_url(value)
    host = (urlsplit(url).hostname or "") if url else ""
    name, dot, tld = host.rpartition(".")
    return url if name and dot and len(tld) >= 2 and tld.isalpha() else None


async def _no_events(
    node: str,
    status: EventStatus,
    message: str,
    *,
    duration_ms: int | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    return None


class QuickCheckService:
    """Args:
    session: Main database session (reads the workspace context, writes the audit entry).
    pipeline: The investigation pipeline the worker runs.
    limiter: Checks per user (QUICK_CHECK_RATE_LIMIT_*).
    max_chars: Longest text accepted.
    """

    def __init__(
        self, session: Session, pipeline: Pipeline, limiter: AttemptLimiter, *, max_chars: int
    ) -> None:
        self._session = session
        self._pipeline = pipeline
        self._limiter = limiter
        self._max_chars = max_chars

    async def check(self, principal: Principal, text: str, ip: str | None) -> QuickCheckResult:
        """Rate `text` (any role may).

        Raises:
            ValidationFailed: blank, or longer than `max_chars`.
            RateLimited: the caller ran too many checks in the window.
            ExternalServiceUnavailable: a pipeline step ran past its deadline.
        """
        if not text.strip():
            raise ValidationFailed(EMPTY_MESSAGE)
        if len(text) > self._max_chars:
            raise ValidationFailed(
                f"Quick Check takes up to {self._max_chars:,} characters; open a case for longer "
                "evidence."
            )
        retry_after = self._limiter.hit(principal.user_id)
        if retry_after is not None:
            raise RateLimited(
                f"Too many Quick Checks. Try again in {retry_after} seconds.",
                retry_after_seconds=retry_after,
            )
        url = single_url(text)
        kind: InputKind = "url" if url else "text"
        report, hits = await self._run(principal.workspace_id, url or text, kind)
        AuditLogRepository(self._session).record(
            action="quick_check",
            target_type="quick_check",
            workspace_id=principal.workspace_id,
            actor_user_id=principal.user_id,
            ip=ip,
            detail={"input": kind, "risk_level": report.risk_level},
        )
        self._session.commit()
        return QuickCheckResult(kind, report, hits)

    async def _run(
        self, workspace_id: str, content: str, kind: InputKind
    ) -> tuple[CaseReport, list[WatchlistHit]]:
        scratch = create_scratch_engine()
        try:
            with Session(scratch, expire_on_commit=False) as session:
                copy_workspace_context(self._session, session, workspace_id)
                self._session.commit()  # end the read; nothing is held while the pipeline runs
                request = _scratch_case(session, workspace_id, content, kind)
                try:
                    report = await self._pipeline.run(session, request, _no_events)
                except TimeoutError as exc:
                    raise ExternalServiceUnavailable(TIMEOUT_MESSAGE) from exc
                entries = WatchlistRepository(session).entries_matched_by_run(
                    workspace_id, request.run_id
                )
                hits = [
                    WatchlistHit(e.entity_type, safe_label(e.entity_type, e.value), e.status)
                    for e in entries
                ]
        finally:
            scratch.dispose()
        return CaseReport.model_validate(report), hits


def _scratch_case(session: Session, workspace_id: str, content: str, kind: InputKind) -> RunRequest:
    """A case with the text as its one evidence item (as pasted text or a URL item would be
    stored) and a queued run, in the scratch database."""
    case = CaseRepository(session).create(workspace_id=workspace_id, title="Quick Check")
    raw = content.encode("utf-8")
    EvidenceRepository(session).create(
        workspace_id=workspace_id,
        case_id=case.id,
        kind=kind,
        source_name=content[:255] if kind == "url" else "Pasted text",
        sha256=sha256_bytes(raw),
        content_text=content,
        size_bytes=len(raw),
        mime_type="text/uri-list" if kind == "url" else None,
    )
    run = InvestigationRepository(session).create(
        workspace_id=workspace_id, case_id=case.id, requested_by=None
    )
    session.commit()
    return RunRequest(workspace_id, case.id, run.id)
