"""What every specialist agent receives and returns."""

from dataclasses import dataclass
from typing import Protocol

from sqlmodel import Session

from app.core.schemas import AgentFinding, EvidenceItem
from app.decide.service import DecisionService
from app.infra.llm import LlmClient
from app.orchestrator.provenance import Provenance


@dataclass(frozen=True, slots=True)
class AgentContext:
    """Per-run services. Agents commit `session` before awaiting slow external calls."""

    session: Session
    prov: Provenance
    llm: LlmClient
    decisions: DecisionService


class Agent(Protocol):
    name: str
    handles: frozenset[str]  # evidence kinds

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding: ...
