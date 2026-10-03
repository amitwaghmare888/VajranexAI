"""The last pipeline node: build the deterministic CaseReport with the template narrative and
update the case summary. The LLM narrative is a follow-up job (`narrative_follow_up`) that runs
after the run has succeeded, so a slow model never delays the report."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, col, select

from app.agents.url_agent import ti_verdicts
from app.core.schemas import (
    CaseReport,
    ReportClaim,
    ReportIdentifier,
    ReportSupport,
    StageAssessment,
    StagePrediction,
)
from app.corroboration.engine import ClaimDraft
from app.infra.llm import LlmClient
from app.kg.store import GraphStore, SharedEntity
from app.orchestrator.contracts import FollowUp, RunRequest
from app.orchestrator.pipeline import Node, RunState
from app.orchestrator.provenance import Provenance
from app.report.builder import ReportInputs, build_report, entity_counts
from app.report.narrative import write_narrative
from app.repositories.cases import CaseRepository
from app.repositories.models import Artifact, Claim, ToolRun

REPORT_VERSION = "1"
EXCERPT_MAX_CHARS = 200
# Entity types listed as identifiers (names such as Organization and Person are not).
IDENTIFIER_TYPES = ("Phone", "Email", "URL", "Domain", "IP", "Account", "Transaction")


def report_node(llm: LlmClient) -> Node:
    async def run(session: Session, state: RunState, prov: Provenance) -> str:
        pairs: list[tuple[Claim, ClaimDraft]] = state.extras.get("claims", [])
        stage: StageAssessment = state.extras["stage"]
        predictions: list[StagePrediction] = state.extras.get("prediction", [])
        inputs = ReportInputs(
            case_id=state.request.case_id,
            run_id=state.request.run_id,
            claims=_report_claims(session, pairs),
            stage=stage,
            predictions=predictions,
            identifiers=_identifiers(state),
            entity_counts=entity_counts(
                [e.type for f in state.findings for e in f.entities if e.type != "Message"]
            ),
            limitations=state.limitations,
            evidence_count=len(state.evidence),
            claim_templates=frozenset(draft.template_id for _, draft in pairs),
        )
        report = build_report(inputs, datetime.now(UTC)).model_copy(
            update={"narrative_pending": llm.enabled and state.allow_external}
        )
        tool_run = prov.start("report_builder", REPORT_VERSION)
        prov.artifact(tool_run, "case_report", report.model_dump(mode="json"))
        prov.finish(
            tool_run,
            {
                "narrative_source": report.narrative_source,
                "narrative_model": report.narrative_model,
            },
        )
        _update_case_summary(session, state, report.risk_level, stage, predictions)
        state.extras["report"] = report.model_dump(mode="json")
        pending = "; LLM narrative follows" if report.narrative_pending else ""
        return f"Risk {report.risk_level.lower()}; template narrative{pending}"

    return run


def narrative_follow_up(llm: LlmClient) -> Callable[[dict[str, Any]], FollowUp]:
    """Build the follow-up job that asks `vx-narrate` for the narrative (fact-checked, template
    kept on any failure) and records it as its own tool run and artifact."""

    def for_report(report_json: dict[str, Any]) -> FollowUp:
        async def run(session: Session, request: RunRequest) -> tuple[dict[str, Any], str]:
            report = CaseReport.model_validate(report_json)
            prov = Provenance(session, request)
            tool_run = prov.start("narrative_writer", REPORT_VERSION)
            session.commit()  # no open write transaction while the LLM writes
            written = (await write_narrative(llm, report)).model_copy(
                update={"narrative_pending": False}
            )
            payload = {
                "narrative": written.narrative,
                "source": written.narrative_source,
                "model": written.narrative_model,
            }
            prov.artifact(tool_run, "case_narrative", payload)
            prov.finish(tool_run, {"narrative_source": written.narrative_source})
            if written.narrative_source == "llm":
                message = f"Narrative written by {written.narrative_model or 'the LLM'}"
            else:
                message = "The LLM narrative was unavailable or failed the fact check"
            return written.model_dump(mode="json"), message

        return run

    return for_report


def _report_claims(session: Session, pairs: list[tuple[Claim, ClaimDraft]]) -> list[ReportClaim]:
    ids = [s.artifact_id for _, draft in pairs for s in draft.supports]
    rows = session.exec(
        select(Artifact, ToolRun)
        .join(ToolRun, col(ToolRun.id) == col(Artifact.tool_run_id))
        .where(col(Artifact.id).in_(ids))
    ).all()
    info = {artifact.id: (run.tool, artifact.span_text) for artifact, run in rows}
    return [
        ReportClaim(
            id=claim.id,
            statement=claim.statement,
            status=draft.status,
            severity=draft.severity,
            confidence=draft.confidence,
            stage=draft.stage,
            mitre_ids=list(draft.mitre_ids),
            support=[
                ReportSupport(
                    artifact_id=s.artifact_id,
                    tool=info.get(s.artifact_id, ("unknown", None))[0],
                    family=s.family,
                    excerpt=_excerpt(info.get(s.artifact_id, ("", None))[1]),
                )
                for s in draft.supports
            ],
        )
        for claim, draft in sorted(pairs, key=lambda pair: -pair[1].confidence)
    ]


def _excerpt(span: str | None) -> str | None:
    return span[:EXCERPT_MAX_CHARS] if span else None


def _identifiers(state: RunState) -> list[ReportIdentifier]:
    shared: list[SharedEntity] = state.extras.get("shared_entities", [])
    others = {item.key: item.other_case_ids for item in shared}
    verdicts = ti_verdicts(s for finding in state.findings for s in finding.signals)
    seen: dict[str, ReportIdentifier] = {}
    for finding in state.findings:
        for entity in finding.entities:
            key = f"{entity.type}:{entity.value}"
            if entity.type in IDENTIFIER_TYPES and key not in seen:
                seen[key] = ReportIdentifier(
                    type=entity.type,
                    value=entity.value,
                    label=entity.raw,
                    other_case_ids=others.get(key, []),
                    threat_intel=verdicts.get(entity.value, {}) if entity.type == "URL" else {},
                )
    return list(seen.values())


def _update_case_summary(
    session: Session,
    state: RunState,
    risk: str,
    stage: StageAssessment,
    predictions: list[StagePrediction],
) -> None:
    cases = CaseRepository(session)
    case = cases.get(state.request.workspace_id, state.request.case_id)
    if case is None:
        return
    case.risk_level = risk
    case.current_stage = stage.current
    case.current_stage_confidence = stage.confidence if stage.current else None
    case.predicted_next_json = [
        {"stage": p.stage, "probability": p.probability} for p in predictions
    ]
    linked = {c for item in state.extras.get("shared_entities", []) for c in item.other_case_ids}
    case.linked_case_count = len(linked)
    cases.touch(case)
    # The cases this run links to gained a link too: refresh their counts.
    store: GraphStore | None = state.extras.get("graph")
    ws = state.request.workspace_id
    for other_id in linked if store is not None else ():
        other = cases.get(ws, other_id)
        if other is not None and store is not None:
            shared = store.shared_entities(ws, other_id)
            other.linked_case_count = len({c for item in shared for c in item.other_case_ids})
            session.add(other)
