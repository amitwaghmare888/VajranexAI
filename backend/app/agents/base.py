"""What every specialist agent receives and returns."""

from dataclasses import dataclass, field
from typing import Protocol

from sqlmodel import Session

from app.core.schemas import AgentFinding, EvidenceItem
from app.decide.service import DecisionService
from app.infra.isolated import ParserRunner
from app.infra.llm import LlmClient
from app.infra.storage import EvidenceStore
from app.orchestrator.provenance import Provenance
from app.tools.ocr import OcrEngine


@dataclass(frozen=True, slots=True)
class AgentTools:
    """Local file tools: the evidence store, the child-process parser runner and OCR (None when
    Tesseract is not installed)."""

    files: EvidenceStore
    parse: ParserRunner
    ocr: OcrEngine | None = None

    @property
    def ocr_version(self) -> str:
        return f"tesseract:{self.ocr.lang}" if self.ocr else "none"


@dataclass(frozen=True, slots=True)
class AgentContext:
    """Per-run services. Agents commit `session` before awaiting slow external calls. Agents
    append report limitations (a source unavailable, a file unreadable) to `notes`."""

    session: Session
    prov: Provenance
    llm: LlmClient
    decisions: DecisionService
    tools: AgentTools | None = None
    notes: list[str] = field(default_factory=list)

    def require_tools(self) -> AgentTools:
        if self.tools is None:
            raise RuntimeError("this agent needs the file tools")
        return self.tools


class Agent(Protocol):
    name: str
    handles: frozenset[str]  # evidence kinds

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding: ...
