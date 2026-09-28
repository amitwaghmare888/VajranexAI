"""What every specialist agent receives and returns."""

import asyncio
import time
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from sqlmodel import Session

from app.core.schemas import AgentFinding, EvidenceItem
from app.decide.service import DecisionService
from app.infra.isolated import ParserRunner
from app.infra.llm import LlmClient
from app.infra.storage import EvidenceStore
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.provenance import Provenance
from app.tools.ocr import OcrEngine

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class AgentTools:
    """Local file tools: the evidence store, the child-process parser runner and OCR (None when
    Tesseract is not installed)."""

    files: EvidenceStore
    parse: ParserRunner
    ocr: OcrEngine | None = None
    threat_intel: ThreatIntelService | None = None

    @property
    def ocr_version(self) -> str:
        return f"tesseract:{self.ocr.lang}" if self.ocr else "none"


class Enrichment:
    """The agents node's deadline for external calls (threat intelligence, LLM extraction).

    Calls are started as tasks, so they run alongside each other and alongside local work;
    `wait` gives a call the time left before the deadline (or its own shorter limit) and
    cancels it when that runs out. `budget_seconds=None` means no deadline (tests, scripts).
    """

    def __init__(self, budget_seconds: float | None = None) -> None:
        self.budget_seconds = budget_seconds
        self._deadline = None if budget_seconds is None else time.monotonic() + budget_seconds
        self._tasks: list[asyncio.Task[Any]] = []

    def start(self, call: Coroutine[Any, Any, T]) -> asyncio.Task[T]:
        """Start `call` now; `cancel_pending` stops it if nobody waits for it."""
        task = asyncio.ensure_future(call)
        self._tasks.append(task)
        return task

    async def wait(self, call: Awaitable[T], limit: float | None = None) -> T | None:
        """The result of `call`, or None when it did not finish within `limit` seconds or before
        the deadline; it is then cancelled."""
        bounds = [b for b in (limit, self.remaining()) if b is not None]
        try:
            return await asyncio.wait_for(call, min(bounds) if bounds else None)
        except TimeoutError:
            return None

    def remaining(self) -> float | None:
        if self._deadline is None:
            return None
        return max(0.0, self._deadline - time.monotonic())

    @property
    def exhausted(self) -> bool:
        return self.remaining() == 0.0

    def cancel_pending(self) -> None:
        for task in self._tasks:
            task.cancel()


# Sub-progress of the agents node: a short message (never an identifier, URL, phone number or
# file name) and optional done/total counts.
Progress = Callable[[str, int | None, int | None], Awaitable[None]]


async def _no_progress(message: str, done: int | None = None, total: int | None = None) -> None:
    return None


@dataclass(frozen=True, slots=True)
class AgentContext:
    """Per-run services. Agents commit `session` before awaiting slow external calls. Agents
    record report limitations (a source unavailable, a file unreadable) with `note`."""

    session: Session
    prov: Provenance
    llm: LlmClient
    decisions: DecisionService
    tools: AgentTools | None = None
    notes: list[str] = field(default_factory=list)
    # False when the workspace is in offline mode: no external lookups at all.
    allow_external: bool = True
    enrichment: Enrichment = field(default_factory=Enrichment)
    on_progress: Progress = _no_progress

    async def progress(
        self, message: str, done: int | None = None, total: int | None = None
    ) -> None:
        """Report sub-progress. Commits first: the event is written on its own connection."""
        self.session.commit()
        await self.on_progress(message, done, total)

    def note(self, text: str) -> None:
        """Add a report limitation once, however many URLs or sources hit the same one."""
        if text not in self.notes:
            self.notes.append(text)

    def require_tools(self) -> AgentTools:
        if self.tools is None:
            raise RuntimeError("this agent needs the file tools")
        return self.tools


class Agent(Protocol):
    name: str
    handles: frozenset[str]  # evidence kinds

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding: ...
