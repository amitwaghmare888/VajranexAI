"""Pipeline nodes that need injected services, as closures over those services."""

import structlog
from sqlmodel import Session

from app.agents import REGISTRY
from app.agents.base import AgentContext
from app.core.config import Settings
from app.decide.service import DecisionService
from app.infra.llm import LlmClient
from app.kg.neo4j_store import create_graph_store
from app.kg.store import rows_for_finding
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


def kg_write_node(settings: Settings) -> Node:
    """Merge every finding into the knowledge graph, then read back the graph features."""

    async def run(session: Session, state: RunState, prov: Provenance) -> str:
        store, note = create_graph_store(settings, session)
        if note:
            state.limitations.append(note)
        ws, case_id = state.request.workspace_id, state.request.case_id
        tool_run = prov.start("kg_writer", "1")
        n_nodes = n_edges = 0
        for finding in state.findings:
            nodes, edges = rows_for_finding(case_id, finding)
            store.upsert(ws, case_id, nodes, edges)
            n_nodes, n_edges = n_nodes + len(nodes), n_edges + len(edges)
        features = store.graph_features(ws, case_id)
        shared = store.shared_entities(ws, case_id)
        prov.artifact(tool_run, "graph_features", features)
        prov.finish(tool_run, {"nodes": n_nodes, "edges": n_edges, "shared": len(shared)})
        state.extras.update(graph=store, graph_features=features, shared_entities=shared)
        return f"Merged {n_nodes} nodes and {n_edges} edges; {len(shared)} shared with other cases"

    return run
