"""Assemble the investigation pipeline from its nodes and their dependencies."""

from dataclasses import dataclass

from app.core.config import Settings
from app.decide.service import DecisionService
from app.infra.llm import LlmClient
from app.orchestrator.nodes import (
    agents_node,
    classify_stage,
    corroborate_node,
    kg_write_node,
    predict_next_stage,
)
from app.orchestrator.pipeline import InvestigationPipeline, NodeSpec, ingest
from app.orchestrator.report_node import narrative_follow_up, report_node


@dataclass(frozen=True, slots=True)
class PipelineDeps:
    settings: Settings
    llm: LlmClient
    decisions: DecisionService


def build_pipeline(deps: PipelineDeps, *, node_timeout_seconds: float) -> InvestigationPipeline:
    nodes = [
        NodeSpec("ingest", "Verifying evidence hashes", ingest),
        NodeSpec("agents", "Analysing evidence", agents_node(deps.llm, deps.decisions)),
        NodeSpec("kg_write", "Writing the knowledge graph", kg_write_node(deps.settings)),
        NodeSpec("corroborate", "Corroborating claims", corroborate_node()),
        NodeSpec("classify_stage", "Classifying the fraud stage", classify_stage),
        NodeSpec("predict_next", "Predicting the next stage", predict_next_stage),
        NodeSpec("build_report", "Writing the report", report_node(deps.llm)),
    ]
    return InvestigationPipeline(
        nodes,
        node_timeout_seconds=node_timeout_seconds,
        follow_up=narrative_follow_up(deps.llm),
    )
