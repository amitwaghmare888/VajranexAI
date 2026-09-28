"""Assemble the investigation pipeline from its nodes and their dependencies."""

import functools
from dataclasses import dataclass

from app.agents.base import AgentTools
from app.core.config import Settings
from app.decide.service import DecisionService
from app.infra.isolated import run_parser
from app.infra.llm import LlmClient
from app.infra.storage import EvidenceStore
from app.infra.threat_intel import ThreatIntelService
from app.orchestrator.nodes import (
    agents_node,
    classify_stage,
    corroborate_node,
    kg_write_node,
    predict_next_stage,
)
from app.orchestrator.pipeline import InvestigationPipeline, NodeSpec, ingest_node
from app.orchestrator.report_node import narrative_follow_up, report_node
from app.tools.ocr import OcrEngine


@dataclass(frozen=True, slots=True)
class PipelineDeps:
    settings: Settings
    llm: LlmClient
    decisions: DecisionService
    # Evidence files; defaults to the store under `settings.upload_dir`.
    store: EvidenceStore | None = None
    ocr: OcrEngine | None = None
    threat_intel: ThreatIntelService | None = None


def build_pipeline(deps: PipelineDeps, *, node_timeout_seconds: float) -> InvestigationPipeline:
    store = deps.store or EvidenceStore(deps.settings.upload_dir)
    tools = AgentTools(
        files=store,
        parse=functools.partial(run_parser, timeout=deps.settings.parser_timeout_seconds),
        ocr=deps.ocr,
        threat_intel=deps.threat_intel,
    )
    nodes = [
        NodeSpec("ingest", "Verifying evidence hashes", ingest_node(store)),
        NodeSpec(
            "agents",
            "Analysing evidence",
            agents_node(
                deps.llm,
                deps.decisions,
                tools,
                enrichment_budget_seconds=deps.settings.agents_enrichment_budget_seconds,
            ),
        ),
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
