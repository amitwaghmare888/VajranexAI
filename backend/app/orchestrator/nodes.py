"""Pipeline nodes that need injected services, as closures over those services."""

import structlog
from sqlmodel import Session

from app.agents import REGISTRY
from app.agents.base import AgentContext
from app.decide.service import DecisionService
from app.infra.llm import LlmClient
from app.orchestrator.pipeline import Node, RunState
from app.orchestrator.provenance import Provenance

logger = structlog.get_logger(__name__)


def agents_node(llm: LlmClient, decisions: DecisionService) -> Node:
    """Run the matching specialist agent on every evidence item.

    A failing agent never fails the run: the failure becomes a report limitation.
    """

    async def run(session: Session, state: RunState, prov: Provenance) -> str:
        ctx = AgentContext(session=session, prov=prov, llm=llm, decisions=decisions)
        for evidence in state.evidence:
            agent = next((a for a in REGISTRY if evidence.kind in a.handles), None)
            if agent is None:
                state.limitations.append(f"No agent analyses {evidence.kind} evidence yet.")
                continue
            try:
                state.findings.append(await agent.run(evidence, ctx))
            except Exception as exc:
                session.rollback()
                logger.exception("agent_failed", agent=agent.name, evidence_id=evidence.id)
                state.limitations.append(
                    f"{agent.name} could not analyse one evidence item ({type(exc).__name__})."
                )
        if not llm.enabled:
            state.limitations.append(
                "LLM extraction was off (offline mode): organisations and roles come only from "
                "pattern rules."
            )
        if decisions.status.active == "rules":
            state.limitations.append(
                "The decision layer used its rules backend (keyword heuristics), not a trained "
                "model."
            )
        signals = sum(len(f.signals) for f in state.findings)
        entities = sum(len(f.entities) for f in state.findings)
        return f"{len(state.findings)} finding(s): {signals} signals, {entities} entities"

    return run
