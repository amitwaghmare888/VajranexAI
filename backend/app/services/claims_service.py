"""Claims of a case with their corroboration chains, and investigator feedback on them.

A chain step is one supporting artifact: its family, the tool and source behind it, what that
source said, when the tool ran, and the evidence it read (name, SHA-256 and an excerpt with the
matched span marked by offsets, so the UI can highlight it while rendering the text as text).
Feedback (Confirm or Reject) is stored per user and time for evaluation and audited.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from sqlmodel import Session, col, select

from app.core.clock import as_utc
from app.core.errors import NotFound
from app.core.text import plural
from app.infra.threat_intel import SOURCE_LABELS
from app.repositories.audit_log import AuditLogRepository
from app.repositories.cases import CaseRepository
from app.repositories.claims import ClaimRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import (
    Artifact,
    Claim,
    ClaimFeedback,
    ClaimSupport,
    Evidence,
    ToolRun,
)
from app.services.auth_service import Principal

FeedbackVerdict = Literal["confirmed", "rejected"]
EXCERPT_CONTEXT_CHARS = 80  # evidence text shown on each side of the matched span
TOOL_LABELS = {
    "scam_patterns": "Pattern rules",
    "decision_layer": "Decision layer",
    "llm_extraction": "LLM extraction",
    "pdf_metadata": "Document metadata",
    "url_heuristics": "URL heuristics",
    "telecom_events": "Telecom simulation",
    "kg_query": "Knowledge graph",
}


@dataclass(frozen=True, slots=True)
class Excerpt:
    text: str
    highlight_start: int  # the matched span is text[highlight_start:highlight_end]
    highlight_end: int


@dataclass(frozen=True, slots=True)
class ChainLink:
    artifact_id: str
    family: str
    weight: float
    tool: str
    source: str
    verdict: str
    ran_at: datetime
    evidence_id: str | None
    evidence_name: str | None
    evidence_sha256: str | None
    excerpt: Excerpt | None


@dataclass(frozen=True, slots=True)
class ClaimView:
    claim: Claim
    chain: list[ChainLink]
    feedback: tuple[ClaimFeedback, str] | None  # newest feedback and who gave it


class ClaimsService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._cases = CaseRepository(session)
        self._claims = ClaimRepository(session)
        self._audit = AuditLogRepository(session)

    def for_case(self, principal: Principal, case_id: str) -> list[ClaimView]:
        """Claims of the case's latest succeeded run, highest confidence first (empty before
        the first run).

        Raises:
            NotFound: the case is not in the caller's workspace.
        """
        ws = principal.workspace_id
        if self._cases.get(ws, case_id) is None:
            raise NotFound("Case not found")
        run = InvestigationRepository(self._session).latest_succeeded(ws, case_id)
        if run is None:
            return []
        claims = self._claims.list_for_run(ws, run.id)
        ids = [claim.id for claim in claims]
        chains = self._chains(ids)
        feedback = self._claims.latest_feedback(ws, ids)
        return [ClaimView(c, chains.get(c.id, []), feedback.get(c.id)) for c in claims]

    def give_feedback(
        self, principal: Principal, claim_id: str, verdict: FeedbackVerdict, ip: str | None
    ) -> tuple[ClaimFeedback, str]:
        """Store the caller's Confirm or Reject on a claim (audited); returns it with the name.

        Raises:
            NotFound: the claim is not in the caller's workspace.
        """
        ws = principal.workspace_id
        self._claims.add_feedback(ws, claim_id, principal.user_id, verdict)
        self._audit.record(
            action="update",
            target_type="claim",
            target_id=claim_id,
            workspace_id=ws,
            actor_user_id=principal.user_id,
            ip=ip,
            detail={"feedback": verdict},
        )
        self._session.commit()
        return self._claims.latest_feedback(ws, [claim_id])[claim_id]

    def _chains(self, claim_ids: Sequence[str]) -> dict[str, list[ChainLink]]:
        rows = self._session.exec(
            select(ClaimSupport, Artifact, ToolRun, Evidence)
            .join(Artifact, col(Artifact.id) == col(ClaimSupport.artifact_id))
            .join(ToolRun, col(ToolRun.id) == col(Artifact.tool_run_id))
            .outerjoin(Evidence, col(Evidence.id) == col(ToolRun.evidence_id))
            .where(col(ClaimSupport.claim_id).in_(claim_ids))
        ).all()
        chains: dict[str, list[ChainLink]] = {}
        for support, artifact, run, evidence in rows:
            chains.setdefault(support.claim_id, []).append(_link(support, artifact, run, evidence))
        for links in chains.values():
            links.sort(key=lambda link: (-link.weight, link.family, link.artifact_id))
        return chains


def _link(
    support: ClaimSupport, artifact: Artifact, run: ToolRun, ev: Evidence | None
) -> ChainLink:
    payload = artifact.payload_json
    source = (
        SOURCE_LABELS.get(str(payload.get("source")), "Threat intelligence")
        if artifact.kind == "ti_verdict"
        else TOOL_LABELS.get(run.tool, run.tool.replace("_", " ").capitalize())
    )
    return ChainLink(
        artifact_id=artifact.id,
        family=support.family,
        weight=support.weight,
        tool=run.tool,
        source=source,
        verdict=verdict_label(artifact.kind, payload),
        ran_at=as_utc(run.finished_at or run.started_at),
        evidence_id=ev.id if ev else None,
        evidence_name=ev.source_name if ev else None,
        evidence_sha256=ev.sha256 if ev else None,
        excerpt=excerpt(ev.content_text if ev else None, artifact.span_text),
    )


def verdict_label(kind: str, payload: dict[str, Any]) -> str:
    """What the artifact says, in a few words ("Malicious · 0.90", a pattern's reason)."""
    if kind == "ti_verdict":
        return (
            f"{str(payload.get('verdict', 'unknown')).capitalize()} · {payload.get('score', 0):.2f}"
        )
    if kind == "decision_answer":
        question = str(payload.get("question_id", "")).replace("_", " ")
        return f"{question.capitalize()} · p {payload.get('probability', 0):.2f}"
    if kind == "telecom_event":
        return f"Simulated {str(payload.get('event', 'event')).replace('_', ' ').lower()}"
    if kind in ("company_mention", "brand_mention", "llm_organization"):
        return f"Names {payload.get('name', 'an organisation')}"
    if kind == "shared_entity":
        return f"Seen in {plural(len(payload.get('other_case_ids', [])), 'other case')}"
    for key in ("reason", "detail", "indicator", "heuristic"):
        if payload.get(key):
            return str(payload[key])
    return kind.replace("_", " ").capitalize()


def excerpt(text: str | None, span: str | None) -> Excerpt | None:
    """The evidence text around `span`, with the span's offsets; the span alone when the
    evidence has no text or does not contain it (a PDF's metadata, for example)."""
    if not span:
        return None
    found = re.search(re.escape(span), text or "", re.IGNORECASE)
    if text is None or found is None:
        return Excerpt(span, 0, len(span))
    start = found.start()
    left = max(0, start - EXCERPT_CONTEXT_CHARS)
    right = min(len(text), start + len(span) + EXCERPT_CONTEXT_CHARS)
    prefix = "…" if left else ""
    suffix = "…" if right < len(text) else ""
    body = prefix + text[left:right] + suffix
    offset = len(prefix) + start - left
    return Excerpt(body, offset, offset + found.end() - start)
