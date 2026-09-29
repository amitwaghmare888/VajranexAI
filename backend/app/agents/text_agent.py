"""Text agent: pasted messages and chats (English, Hinglish, Hindi).

Four tool runs per evidence item:
1. `scam_patterns` (family `lexical`): KAVACH-ported and VAJRANEX regex patterns, and the
   organisations the text names (a "Pvt Ltd" company, or a known brand outside any link).
2. `identifier_extractor`: phones, emails, URLs, domains, UPI IDs, accounts, amounts (entities).
3. `decision_layer`: typed indicator answers and a stage choice. Its family is the backend that
   answered: the rules backend is keyword-based, so it is `lexical` like the patterns and never
   corroborates them; Laya is `laya`; the LLM backend is `llm`.
4. `llm_extraction` (family `llm`, optional): organisations, roles and indicators with spans.

The LLM call starts first and runs alongside the local steps (it needs only the text); its
answer is recorded last, so the provenance order is the same as when it ran after them.
"""

import dataclasses
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.agents.base import AgentContext
from app.agents.llm_extraction import TASK, TextExtraction, verified
from app.core.normalize import organization_key
from app.core.schemas import (
    AgentFinding,
    Entity,
    EvidenceItem,
    Relation,
    Severity,
    Signal,
    SignalFamily,
    StageHint,
    StageId,
)
from app.decide.questions import BENIGN, FRAUD_RELATED_ID, OTHER, QUESTION_SET_VERSION, STAGE
from app.infra.llm import LlmCallMeta, LlmResult
from app.repositories.models import ToolRun
from app.tools import scam_patterns, url_intel
from app.tools.identifiers import domain_of, extract_identifiers

# Decision layer bands (jev-decision-layer skill): >= 0.75 is a signal, 0.45 to 0.75 context.
SIGNAL_THRESHOLD = 0.75
CONTEXT_THRESHOLD = 0.45
MIN_STAGE_PROBABILITY = 0.3
LLM_SIGNAL_CONFIDENCE = 0.7

# Severity of a decision-layer indicator when it passes SIGNAL_THRESHOLD.
DECISION_SEVERITY: dict[str, Severity] = {
    "requests_otp_or_password": "CRITICAL",
    "requests_payment_or_fee": "HIGH",
    "link_requests_login_or_kyc": "HIGH",
    FRAUD_RELATED_ID: "HIGH",
    "threatens_consequence": "MEDIUM",
    "impersonates_authority": "MEDIUM",
    "moves_off_platform": "MEDIUM",
    "unrealistic_offer": "MEDIUM",
    "urgency": "LOW",
}
# Signal family of each decision backend (see the module docstring).
DECISION_FAMILY: dict[str, SignalFamily] = {"rules": "lexical", "laya": "laya", "llm": "llm"}
LLM_STAGE: dict[str, StageId] = {
    "payment_request": "S7_FINANCIAL_EXPLOITATION",
    "credential_request": "S4_CREDENTIAL_HARVEST",
    "off_platform": "S2_SOCIAL_ENGINEERING",
    "urgency": "S2_SOCIAL_ENGINEERING",
    "impersonation": "S5_IMPERSONATION",
    "unrealistic_offer": "S1_INITIAL_CONTACT",
}


def pattern_confidence(weight: int) -> float:
    """KAVACH weight (5 to 25) to a signal confidence: 5 -> 0.50, 10 -> 0.60, 25 -> 0.90."""
    return round(min(0.95, 0.4 + weight / 50), 2)


class _Finding:
    """Collects entities, relations, signals and per-stage hints for one evidence item."""

    def __init__(self, evidence: EvidenceItem) -> None:
        self.evidence = evidence
        self.message = Entity(type="Message", value=evidence.id, raw=evidence.source_name)
        self.entities: dict[tuple[str, str], Entity] = {}
        self.relations: list[Relation] = []
        self.signals: list[Signal] = []
        self.hints: dict[tuple[StageId, str], StageHint] = {}
        self.tool_run_ids: list[str] = []
        self.lexical: SignalFamily = "lexical"

    def entity(self, entity: Entity) -> Entity:
        return self.entities.setdefault((entity.type, entity.value), entity)

    def hint(
        self, stage: StageId, confidence: float, reason: str, artifact_id: str, source: str
    ) -> None:
        """One hint per stage and source; repeated hits of a source combine by noisy-OR."""
        current = self.hints.get((stage, source))
        if current is None:
            self.hints[(stage, source)] = StageHint(
                stage=stage,
                confidence=round(confidence, 2),
                reason=reason,
                artifact_ids=[artifact_id],
            )
            return
        combined = 1 - (1 - current.confidence) * (1 - confidence)
        self.hints[(stage, source)] = current.model_copy(
            update={
                "confidence": round(combined, 2),
                "artifact_ids": [*current.artifact_ids, artifact_id],
            }
        )

    def build(self, agent: str, summary: str) -> AgentFinding:
        return AgentFinding(
            agent=agent,
            evidence_id=self.evidence.id,
            tool_run_ids=self.tool_run_ids,
            entities=list(self.entities.values()),
            relations=self.relations,
            signals=self.signals,
            stage_hints=list(self.hints.values()),
            summary=summary,
        )


class TextAgent:
    name = "text_agent"
    handles = frozenset({"text", "chat"})

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding:
        _, finish = await self.start(evidence, ctx)
        return await finish()

    async def start(
        self, evidence: EvidenceItem, ctx: AgentContext
    ) -> tuple[AgentFinding, Callable[[], Awaitable[AgentFinding]]]:
        """Run the local steps, with the LLM extraction started alongside them.

        Returns the finding so far (local steps only) and a function that waits for the LLM
        (within the extraction timeout and the enrichment budget), records its answer and
        returns the complete finding. The caller may do other work in between: the agents
        node checks the links found meanwhile (the LLM never adds links).
        """
        text = evidence.text or ""
        started = time.monotonic()
        llm_call = ctx.enrichment.start(
            ctx.llm.structured(TASK, text, TextExtraction, allow_external=ctx.allow_external)
        )
        found = _Finding(evidence)
        # Text read from a screenshot is a separate source (the image), family "ocr".
        found.lexical = "ocr" if evidence.origin == "ocr" else "lexical"
        score = self._patterns(text, ctx, found)
        n_identifiers = self._identifiers(text, ctx, found)
        ctx.session.commit()  # no open write transaction while awaiting slow calls
        fraud = await self._decide(text, ctx, found)
        llm_run = ctx.prov.start("llm_extraction", "1", evidence_id=evidence.id)
        found.tool_run_ids.append(llm_run.id)
        ctx.session.commit()

        async def finish() -> AgentFinding:
            result = await ctx.enrichment.wait(llm_call, ctx.llm.extract_timeout_seconds)
            if result is None:  # cancelled at the extraction timeout or the budget
                elapsed = round((time.monotonic() - started) * 1000, 1)
                meta = LlmCallMeta(ctx.llm.extract_combo, "timeout", latency_ms=elapsed)
                result = LlmResult[TextExtraction](None, meta)
            llm_outcome = self._record_llm(result, text, ctx, found, llm_run)
            summary = (
                f"{len([s for s in found.signals if s.name.startswith('pattern:')])} pattern "
                f"hits (score {score}, {scam_patterns.verdict(score)}), {n_identifiers} "
                f"identifiers, fraud likelihood {fraud:.2f}, LLM {llm_outcome}"
            )
            return found.build(self.name, summary)

        return found.build(self.name, "LLM extraction pending"), finish

    def _patterns(self, text: str, ctx: AgentContext, found: _Finding) -> int:
        matches = scam_patterns.scan(text)
        score = scam_patterns.scam_score(matches)
        run = ctx.prov.start("scam_patterns", "kavach-port-1", evidence_id=found.evidence.id)
        found.tool_run_ids.append(run.id)
        for match in matches:
            pattern = match.pattern
            payload = {
                "pattern_id": pattern.id,
                "indicator": pattern.indicator,
                "reason": pattern.reason,
                "weight": pattern.weight,
            }
            artifact = ctx.prov.artifact(run, "pattern_match", payload, span=match.phrase)
            confidence = pattern_confidence(pattern.weight)
            found.signals.append(
                Signal(
                    name=f"pattern:{pattern.id}",
                    family=found.lexical,
                    severity=pattern.severity,
                    confidence=confidence,
                    detail=pattern.reason,
                    artifact_id=artifact.id,
                )
            )
            for stage in scam_patterns.stages_of(pattern):
                found.hint(stage, confidence, pattern.reason, artifact.id, found.lexical)
        company = scam_patterns.company_mention(text)
        named = [(company[0], organization_key(company[0]), "company_mention")] if company else []
        for brand, phrase in url_intel.brands_in(text):
            named.append((phrase, brand, "brand_mention"))
        for raw, value, kind in named:
            artifact = ctx.prov.artifact(run, kind, {"name": raw, "key": value}, span=raw)
            org = found.entity(
                Entity(type="Organization", value=value, raw=raw, artifact_id=artifact.id)
            )
            found.relations.append(
                Relation(src=found.message, rel="CLAIMS_TO_BE", dst=org, artifact_id=artifact.id)
            )
        ctx.prov.finish(run, {"score": score, "verdict": scam_patterns.verdict(score)})
        return score

    def _identifiers(self, text: str, ctx: AgentContext, found: _Finding) -> int:
        identifiers = extract_identifiers(text)
        run = ctx.prov.start("identifier_extractor", "1", evidence_id=found.evidence.id)
        found.tool_run_ids.append(run.id)
        for ident in identifiers:
            payload = {"type": ident.type, "value": ident.value}
            artifact = ctx.prov.artifact(run, "identifier", payload, span=ident.raw)
            entity = found.entity(
                Entity(type=ident.type, value=ident.value, raw=ident.raw, artifact_id=artifact.id)
            )
            domain = domain_of(ident.value) if ident.type == "URL" else None
            if domain:
                host = found.entity(
                    Entity(type="Domain", value=domain, raw=domain, artifact_id=artifact.id)
                )
                found.relations.append(
                    Relation(src=entity, rel="HOSTED_ON", dst=host, artifact_id=artifact.id)
                )
        ctx.prov.finish(run, {"count": len(identifiers)})
        return len(identifiers)

    async def _decide(self, text: str, ctx: AgentContext, found: _Finding) -> float:
        types = sorted({entity.type for entity in found.entities.values()})
        run = ctx.prov.start("decision_layer", QUESTION_SET_VERSION, evidence_id=found.evidence.id)
        found.tool_run_ids.append(run.id)
        ctx.session.commit()
        result = await ctx.decisions.decide(text, types, allow_external=ctx.allow_external)
        family = DECISION_FAMILY[result.backend]
        if family == "lexical":
            family = found.lexical
        for qid, answer in result.answers.items():
            if answer.kind != "noul" or answer.probability < CONTEXT_THRESHOLD:
                continue
            p = answer.probability
            artifact = ctx.prov.artifact(
                run, "decision_answer", {"question_id": qid, "probability": p}
            )
            strong = p >= SIGNAL_THRESHOLD
            found.signals.append(
                Signal(
                    name=f"decide:{qid}",
                    family=family,
                    severity=DECISION_SEVERITY.get(qid, "MEDIUM") if strong else "LOW",
                    confidence=round(p, 2),
                    detail=f"Decision layer ({result.backend}): {qid} = {p:.2f}",
                    artifact_id=artifact.id,
                )
            )
        stage = result.answers.get(STAGE.id)
        if (
            stage
            and stage.value not in (BENIGN, OTHER)
            and stage.probability >= MIN_STAGE_PROBABILITY
        ):
            artifact = ctx.prov.artifact(
                run, "decision_stage", {"stage": stage.value, "probability": stage.probability}
            )
            found.hint(
                stage.value,  # type: ignore[arg-type]  # stage options are StageIds here
                stage.probability,
                f"Decision layer stage choice ({result.backend})",
                artifact.id,
                family,
            )
        meta = result.model_dump(exclude={"answers"})
        ctx.prov.finish(run, meta)
        fraud = result.answers.get(FRAUD_RELATED_ID)
        return fraud.probability if fraud else 0.0

    def _record_llm(
        self,
        result: LlmResult[TextExtraction],
        text: str,
        ctx: AgentContext,
        found: _Finding,
        run: ToolRun,
    ) -> str:
        meta: dict[str, Any] = {
            "llm_used": result.value is not None,
            **dataclasses.asdict(result.meta),
        }
        if result.meta.outcome == "timeout":
            ctx.note(
                f"LLM extraction did not answer within {result.meta.latency_ms / 1000:.0f} s "
                "and was cancelled: organisations and roles come only from pattern rules."
            )
        if result.value is None:
            ctx.prov.finish(run, meta)
            return result.meta.outcome
        extraction = verified(result.value, text)
        for org in extraction.organizations:
            artifact = ctx.prov.artifact(
                run, "llm_organization", {"name": org.value}, span=org.evidence_span
            )
            entity = found.entity(
                Entity(
                    type="Organization",
                    value=organization_key(org.value),
                    raw=org.value,
                    artifact_id=artifact.id,
                )
            )
            found.relations.append(
                Relation(src=found.message, rel="CLAIMS_TO_BE", dst=entity, artifact_id=artifact.id)
            )
        for role in extraction.sender_roles:
            artifact = ctx.prov.artifact(
                run, "llm_role", {"role": role.value}, span=role.evidence_span
            )
            found.entity(
                Entity(
                    type="Person",
                    value=role.value.casefold(),
                    raw=role.value,
                    artifact_id=artifact.id,
                )
            )
        for item in extraction.scam_indicators:
            artifact = ctx.prov.artifact(
                run, "llm_indicator", {"indicator": item.indicator}, span=item.evidence_span
            )
            found.signals.append(
                Signal(
                    name=f"llm:{item.indicator}",
                    family="llm",
                    severity="MEDIUM",
                    confidence=LLM_SIGNAL_CONFIDENCE,
                    detail=f"LLM ({result.meta.model or 'OmniRoute'}): {item.indicator}",
                    artifact_id=artifact.id,
                )
            )
            if item.indicator in LLM_STAGE:
                found.hint(
                    LLM_STAGE[item.indicator],
                    LLM_SIGNAL_CONFIDENCE,
                    f"LLM: {item.indicator}",
                    artifact.id,
                    "llm",
                )
        ctx.prov.finish(run, meta)
        return f"{result.meta.outcome} ({result.meta.model})"
