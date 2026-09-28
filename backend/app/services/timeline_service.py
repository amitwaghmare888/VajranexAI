"""Case timeline: evidence in the order it happened, each item with its stage hints.

Time of an item, in order of preference: its own time (a chat message's timestamp, a PDF's
creation date, a telecom event's time), else when it was added to the case. A chat export is
shown through its messages and a screenshot through itself (with the hints of its OCR text).

Stage hints are local and explainable: the scam patterns found in the item's text (the same
patterns the text agent uses), or, for files whose text is only read during a run (PDFs), the
pattern matches the latest run recorded for that item. No LLM is involved.
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlmodel import Session, col, select

from app.core.clock import as_utc
from app.core.errors import NotFound
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import Artifact, Evidence, ToolRun
from app.tools import scam_patterns

EXCERPT_CHARS = 280
_BY_ID = {pattern.id: pattern for pattern in scam_patterns.PATTERNS}


@dataclass(frozen=True, slots=True)
class TimelineHint:
    stage: str
    reason: str


@dataclass(frozen=True, slots=True)
class TimelineItem:
    evidence_id: str
    kind: str
    source_name: str
    occurred_at: datetime
    # "message", "document", "event" (own time) or "added" (upload time as fallback)
    time_source: str
    sender: str | None
    excerpt: str | None
    media: str | None
    parent_evidence_id: str | None
    stage_hints: list[TimelineHint] = field(default_factory=list)
    simulated: bool = False  # generated evidence (the SIM swap simulation)


class TimelineService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._cases = CaseRepository(session)
        self._evidence = EvidenceRepository(session)

    def timeline(self, workspace_id: str, case_id: str) -> list[TimelineItem]:
        """Timeline of a case. Raises `NotFound` for unknown cases and other workspaces'."""
        if self._cases.get(workspace_id, case_id) is None:
            raise NotFound("Case not found")
        rows = self._evidence.list_for_case(workspace_id, case_id)
        children: dict[str, list[Evidence]] = {}
        for row in rows:
            if row.parent_evidence_id:
                children.setdefault(row.parent_evidence_id, []).append(row)
        matches = self._run_matches(workspace_id, case_id)
        items = []
        for row in rows:
            if row.kind == "chat" and children.get(row.id):
                continue  # shown through its messages
            if row.meta_json.get("origin") == "ocr":
                continue  # shown through its screenshot
            if row.kind == "telecom_event":  # a JSON record: show its description, no patterns
                items.append(self._item(row, "", [], excerpt=row.meta_json.get("description")))
                continue
            text = row.content_text or " ".join(
                c.content_text or "" for c in children.get(row.id, [])
            )
            items.append(self._item(row, text, matches.get(row.id, [])))
        return sorted(items, key=lambda item: item.occurred_at)

    def _item(
        self, row: Evidence, text: str, run_matches: list[str], excerpt: str | None = None
    ) -> TimelineItem:
        meta = row.meta_json
        own = row.occurred_at is not None
        source = {"message": "message", "pdf": "document", "telecom_event": "event"}.get(
            row.kind, "event"
        )
        return TimelineItem(
            evidence_id=row.id,
            kind=row.kind,
            source_name=row.source_name,
            occurred_at=as_utc(row.occurred_at or row.created_at),
            time_source=source if own else "added",
            sender=meta.get("sender"),
            excerpt=(excerpt or text)[:EXCERPT_CHARS] or None,
            media=meta.get("media"),
            parent_evidence_id=row.parent_evidence_id,
            stage_hints=_hints(text, run_matches, meta.get("stage_hint")),
            simulated=meta.get("simulated") is True,
        )

    def _run_matches(self, workspace_id: str, case_id: str) -> dict[str, list[str]]:
        """Pattern ids the latest succeeded run matched, per evidence id."""
        run = InvestigationRepository(self._session).latest_succeeded(workspace_id, case_id)
        if run is None:
            return {}
        rows = self._session.exec(
            select(ToolRun.evidence_id, Artifact.payload_json)
            .join(Artifact, col(Artifact.tool_run_id) == col(ToolRun.id))
            .where(
                ToolRun.investigation_run_id == run.id,
                ToolRun.tool == "scam_patterns",
                Artifact.kind == "pattern_match",
            )
        )
        found: dict[str, list[str]] = {}
        for evidence_id, payload in rows:
            if evidence_id:
                found.setdefault(evidence_id, []).append(str(payload.get("pattern_id")))
        return found


def _hints(
    text: str, run_matches: list[str], event_hint: dict[str, str] | None
) -> list[TimelineHint]:
    """Stages the item points at, one reason per stage (the first pattern that found it)."""
    patterns = [m.pattern for m in scam_patterns.scan(text)] if text else []
    patterns += [_BY_ID[pid] for pid in run_matches if pid in _BY_ID and not text]
    hints: dict[str, TimelineHint] = {}
    if event_hint:
        hints[event_hint["stage"]] = TimelineHint(event_hint["stage"], event_hint["reason"])
    for pattern in patterns:
        for stage in scam_patterns.stages_of(pattern):
            hints.setdefault(stage, TimelineHint(stage, pattern.reason))
    return sorted(hints.values(), key=lambda hint: hint.stage)
