"""Pipeline nodes that need injected services, as closures over those services."""

from collections import Counter
from collections.abc import Awaitable, Callable

import structlog
from sqlmodel import Session

from app.agents import REGISTRY, URL_AGENT
from app.agents.base import AgentContext, AgentTools, Enrichment
from app.agents.text_agent import TextAgent
from app.agents.url_agent import LinkAnswers
from app.core.config import Settings
from app.core.schemas import (
    AgentFinding,
    EvidenceItem,
    Signal,
    SignalFamily,
    StageAssessment,
)
from app.core.text import plural
from app.corroboration.engine import (
    BrandMention,
    LookalikeFact,
    OrganizationFact,
    ReuseFact,
    claims_from_lookalikes,
    claims_from_organizations,
    claims_from_reuse,
    claims_from_signals,
    claims_from_watchlist,
)
from app.decide.service import DecisionService
from app.infra.llm import LlmClient
from app.kg.neo4j_store import create_graph_store
from app.kg.store import SharedEntity, rows_for_finding
from app.orchestrator.pipeline import Node, RunState
from app.orchestrator.provenance import Provenance
from app.orchestrator.watchlist import match_watchlist
from app.repositories.artifacts import ArtifactRepository
from app.repositories.claims import ClaimRepository, SupportInput
from app.stages.classifier import StagedClaim, classify, predict_next
from app.stages.taxonomy import stage_name
from app.tools import url_intel

ENGINE_VERSION = "3"  # 2: per-link claims, brand look-alike claims; 3: EVAL-1 indicators
LOOKALIKE_SIGNAL = "url:brand_lookalike"
STAGES_VERSION = "1"
RULES_DECISION_LIMITATION = (
    "The decision layer ran on its rules backend, which is keyword-based like the pattern "
    "rules. Both count as one lexical source and never corroborate each other; a claim is "
    "confirmed only with an independent source (a screenshot, a document, threat "
    "intelligence or the graph)."
)

logger = structlog.get_logger(__name__)


def agents_node(
    llm: LlmClient,
    decisions: DecisionService,
    tools: AgentTools,
    *,
    enrichment_budget_seconds: float | None = None,
) -> Node:
    """Run the matching specialist agent on every evidence item.

    External calls share one time budget (`enrichment_budget_seconds`): the text agents' LLM
    extraction runs while the found links are checked, and anything still pending when the
    budget runs out is cancelled, recorded as timed out, and the run goes on with the local
    results. A failing agent never fails the run: the failure becomes a report limitation, as
    do the notes agents leave (an unavailable source, an unreadable file).
    """

    async def run(session: Session, state: RunState, prov: Provenance) -> str:
        enrichment = Enrichment(enrichment_budget_seconds)
        ctx = AgentContext(
            session=session,
            prov=prov,
            llm=llm,
            decisions=decisions,
            tools=tools,
            allow_external=state.allow_external,
            enrichment=enrichment,
            on_progress=state.progress,
        )
        try:
            await _run_agents(state, ctx)
        finally:
            enrichment.cancel_pending()  # only calls nobody waited for (the node failed)
        state.limitations.extend(ctx.notes)
        if not llm.enabled or not state.allow_external:
            state.limitations.append(
                "LLM extraction was off (offline mode): organisations and roles come only from "
                "pattern rules."
            )
        if decisions.status.active == "rules":
            state.limitations.append(RULES_DECISION_LIMITATION)
        signals = sum(len(f.signals) for f in state.findings)
        entities = sum(len(f.entities) for f in state.findings)
        return (
            f"{plural(len(state.findings), 'finding')}: {plural(signals, 'signal')}, "
            f"{plural(entities, 'entity', 'entities')}"
        )

    return run


# Progress message per evidence kind (never the file name: it may hold an identifier).
_READING = {
    "text": "Scanning text",
    "chat": "Scanning the chat",
    "pdf": "Reading PDF",
    "url": "Checking the link",
    "telecom_event": "Analysing telecom events",
}
_Finish = Callable[[], Awaitable[AgentFinding]]


async def _run_agents(state: RunState, ctx: AgentContext) -> None:
    """Local analysis of every item (text agents start their LLM call), then the found links,
    then the LLM answers. Findings keep the evidence order."""
    items = [e for e in state.evidence if _analysed(e, state)]
    pending: dict[int, tuple[str, _Finish]] = {}
    for done, evidence in enumerate(items):
        await ctx.progress(_READING.get(evidence.kind, "Analysing evidence"), done, len(items))
        agent = next((a for a in REGISTRY if evidence.kind in a.handles), None)
        if agent is None:
            state.limitations.append(f"No agent analyses {evidence.kind} evidence yet.")
            continue
        try:
            if isinstance(agent, TextAgent):
                partial, finish = await agent.start(evidence, ctx)
                pending[len(state.findings)] = (agent.name, finish)
                state.findings.append(partial)
            else:
                state.findings.append(await agent.run(evidence, ctx))
        except Exception as exc:
            _agent_failed(state, ctx, agent.name, exc)
    if pending and ctx.llm.enabled and ctx.allow_external:
        await ctx.progress("LLM extraction")
    await _check_found_urls(state, ctx)
    if pending and ctx.llm.enabled and ctx.allow_external:
        await ctx.progress("Waiting for LLM extraction")
    for index, (name, finish) in pending.items():
        try:
            state.findings[index] = await finish()
        except Exception as exc:  # the local part of the finding stays
            _agent_failed(state, ctx, name, exc)


def _analysed(evidence: EvidenceItem, state: RunState) -> bool:
    if evidence.kind == "message":
        return False  # its chat export is analysed as one text, with full context
    if evidence.kind == "image":
        if not any(item.parent_id == evidence.id for item in state.evidence):
            state.limitations.append(
                f"No text was read from {evidence.source_name} (OCR unavailable or "
                "no text found); the image is kept with its SHA-256."
            )
        return False  # its OCR text is a derived text item, analysed on its own
    return True


def _agent_failed(state: RunState, ctx: AgentContext, agent: str, exc: Exception) -> None:
    ctx.session.rollback()
    logger.exception("agent_failed", agent=agent, error=type(exc).__name__)
    state.limitations.append(f"{agent} could not analyse one evidence item ({type(exc).__name__}).")


async def _check_found_urls(state: RunState, ctx: AgentContext) -> None:
    """Run the URL agent on links other agents found in text and documents (each URL once,
    under the first evidence item that mentions it)."""
    seen = {
        e.value
        for f in state.findings
        if f.agent == URL_AGENT.name
        for e in f.entities
        if e.type == "URL"
    }
    by_evidence: dict[str, list[str]] = {}
    for finding in list(state.findings):
        for entity in finding.entities:
            if entity.type == "URL" and entity.value not in seen:
                seen.add(entity.value)
                by_evidence.setdefault(finding.evidence_id, []).append(entity.value)
    if not by_evidence:
        return
    try:  # every link of the case in one round of lookups
        answers = await URL_AGENT.check([u for urls in by_evidence.values() for u in urls], ctx)
    except Exception as exc:
        ctx.session.rollback()
        logger.exception("url_checks_failed", error=type(exc).__name__)
        ctx.note(f"url_agent could not check the links ({type(exc).__name__}).")
        answers = LinkAnswers()
    items = {item.id: item for item in state.evidence}
    for evidence_id, urls in by_evidence.items():
        try:
            state.findings.append(URL_AGENT.record(items[evidence_id], urls, answers, ctx))
        except Exception as exc:
            ctx.session.rollback()
            logger.exception("url_agent_failed", evidence_id=evidence_id)
            ctx.note(f"url_agent could not check the links ({type(exc).__name__}).")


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


# Artifact kinds that record an organisation name, and the family of the tool behind them.
_ORGANIZATION_ARTIFACTS: dict[str, SignalFamily] = {
    "company_mention": "lexical",
    "brand_mention": "lexical",
    "llm_organization": "llm",
}


def corroborate_node() -> Node:
    """Build claims from all signals, identifier reuse, watchlist matches and named
    organisations; store them."""

    async def run(session: Session, state: RunState, prov: Provenance) -> str:
        ws, case_id = state.request.workspace_id, state.request.case_id
        signals = [signal for finding in state.findings for signal in finding.signals]
        shared: list[SharedEntity] = state.extras.get("shared_entities", [])
        kg_run = prov.start("kg_query", "1", params={"query": "shared_entities"})
        reuse = [
            ReuseFact(
                type=item.type,
                label=item.label,
                other_cases=len(item.other_case_ids),
                artifact_id=prov.artifact(
                    kg_run,
                    "shared_entity",
                    {"key": item.key, "other_case_ids": item.other_case_ids},
                    span=item.label,
                ).id,
            )
            for item in shared
        ]
        prov.finish(kg_run, {"shared": len(reuse)})
        watchlisted = match_watchlist(session, state, prov)
        organizations = _organization_facts(session, state)
        drafts = [
            *claims_from_signals(signals),
            *claims_from_lookalikes(
                _lookalike_facts(session, state, signals), _brand_mentions(organizations)
            ),
            *claims_from_reuse(reuse),
            *claims_from_watchlist(watchlisted),
            *claims_from_organizations(organizations),
        ]
        corroboration_run = prov.start("corroboration", ENGINE_VERSION)
        repo = ClaimRepository(session)
        claims = [
            (
                repo.create(
                    workspace_id=ws,
                    case_id=case_id,
                    statement=draft.statement,
                    status=draft.status,
                    severity=draft.severity,
                    confidence=draft.confidence,
                    supports=[
                        SupportInput(s.artifact_id, s.family, s.weight) for s in draft.supports
                    ],
                    stage_id=draft.stage,
                    mitre_ids=draft.mitre_ids,
                    investigation_run_id=state.request.run_id,
                    template_id=draft.template_id,
                ),
                draft,
            )
            for draft in drafts
        ]
        counts: Counter[str] = Counter(draft.status for draft in drafts)
        prov.finish(corroboration_run, {"claims": len(drafts), **counts})
        state.extras["claims"] = claims
        return (
            f"{len(drafts)} claims: {counts['CONFIRMED']} confirmed, "
            f"{counts['INFERRED']} inferred, {counts['CONTEXT']} context"
        )

    return run


def _organization_facts(session: Session, state: RunState) -> list[OrganizationFact]:
    artifacts = ArtifactRepository(session)
    facts = []
    for finding in state.findings:
        for entity in finding.entities:
            if entity.type != "Organization" or entity.artifact_id is None:
                continue
            artifact = artifacts.get(state.request.workspace_id, entity.artifact_id)
            family = _ORGANIZATION_ARTIFACTS.get(artifact.kind) if artifact else None
            if family:
                facts.append(OrganizationFact(entity.raw, entity.artifact_id, family))
    return facts


def _lookalike_facts(
    session: Session, state: RunState, signals: list[Signal]
) -> list[LookalikeFact]:
    """Brand look-alike heuristics, with the domain and brand their artifacts recorded."""
    artifacts = ArtifactRepository(session)
    facts = []
    for signal in signals:
        if signal.name != LOOKALIKE_SIGNAL:
            continue
        artifact = artifacts.get(state.request.workspace_id, signal.artifact_id)
        payload = artifact.payload_json if artifact else {}
        brand, domain = payload.get("brand"), payload.get("domain")
        if brand in url_intel.BRAND_NAMES and domain:
            facts.append(
                LookalikeFact(
                    domain=domain,
                    brand=brand,
                    brand_name=url_intel.BRAND_NAMES[brand][0],
                    artifact_id=signal.artifact_id,
                    confidence=signal.confidence,
                    severity=signal.severity,
                )
            )
    return facts


def _brand_mentions(organizations: list[OrganizationFact]) -> list[BrandMention]:
    """The known brands each named organisation refers to ("State Bank of India" -> sbi)."""
    return [
        BrandMention(brand, fact.artifact_id, fact.family)
        for fact in organizations
        for brand, _ in url_intel.brands_in(fact.label)
    ]


async def classify_stage(session: Session, state: RunState, prov: Provenance) -> str:
    """Current stage from agent stage hints and staged claims."""
    hints = [hint for finding in state.findings for hint in finding.stage_hints]
    claims = [
        StagedClaim(
            stage=draft.stage,
            status=draft.status,
            confidence=draft.confidence,
            artifact_ids=[support.artifact_id for support in draft.supports],
            statement=draft.statement,
        )
        for _, draft in state.extras.get("claims", [])
        if draft.stage
    ]
    assessment = classify(hints, claims)
    tool_run = prov.start("stage_classifier", STAGES_VERSION)
    prov.artifact(tool_run, "stage_assessment", assessment.model_dump())
    prov.finish(tool_run, {"current": assessment.current, "reached": len(assessment.reached)})
    state.extras["stage"] = assessment
    # The live lifecycle track fills in from this, before the report exists.
    state.event_data = {"stage": {"current": assessment.current, "reached": assessment.reached}}
    if assessment.current is None:
        return "No fraud stage reached"
    return (
        f"Current stage: {stage_name(assessment.current)} (confidence {assessment.confidence:.2f})"
    )


async def predict_next_stage(session: Session, state: RunState, prov: Provenance) -> str:
    """Top-2 likely next stages from the transition prior and graph-feature boosts."""
    assessment: StageAssessment = state.extras["stage"]
    templates = {draft.template_id for _, draft in state.extras.get("claims", [])}
    predictions = predict_next(
        assessment.current,
        state.extras.get("graph_features", {}),
        templates,
        reached=assessment.reached,
    )
    tool_run = prov.start("next_stage_predictor", STAGES_VERSION)
    prov.artifact(
        tool_run, "stage_prediction", {"predictions": [p.model_dump() for p in predictions]}
    )
    prov.finish(tool_run, {"candidates": len(predictions)})
    state.extras["prediction"] = predictions
    if not predictions:
        return "No prediction without a current stage"
    return "Likely next: " + ", ".join(
        f"{stage_name(p.stage)} ({p.probability:.2f})" for p in predictions
    )
