"""Assemble the investigation pipeline from its nodes and their dependencies."""

from dataclasses import dataclass

from app.decide.service import DecisionService
from app.infra.llm import LlmClient
from app.orchestrator.nodes import agents_node
from app.orchestrator.pipeline import InvestigationPipeline, NodeSpec, ingest


@dataclass(frozen=True, slots=True)
class PipelineDeps:
    llm: LlmClient
    decisions: DecisionService


def build_pipeline(deps: PipelineDeps, *, node_timeout_seconds: float) -> InvestigationPipeline:
    nodes = [
        NodeSpec("ingest", "Verifying evidence hashes", ingest),
        NodeSpec("agents", "Analysing evidence", agents_node(deps.llm, deps.decisions)),
    ]
    return InvestigationPipeline(nodes, node_timeout_seconds=node_timeout_seconds)
