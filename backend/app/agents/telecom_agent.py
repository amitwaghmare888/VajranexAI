"""Telecom agent: simulated SIM swap events (`telecom_event` evidence from `tools/telecom_sim`).

One `telecom_events` tool run per event. The record is read from the evidence text, which the
ingest step verified against its SHA-256 (never from unhashed metadata). The event's KAVACH
rule becomes a `telecom` family signal, the phone and device become entities
(Phone -SIM_EVENT-> Device), and the event hints S6 (account takeover). Every run notes in the
report that the events are simulated.
"""

from app.agents.base import AgentContext
from app.core.schemas import AgentFinding, Entity, EvidenceItem, Relation, Signal, StageHint
from app.tools.telecom_sim import RULES, SIMULATOR, TelecomEvent, rule_confidence

SIMULATED_NOTE = (
    "Telecom events in this case are simulated (SIM swap simulation), not carrier records."
)


class TelecomAgent:
    name = "telecom_agent"
    handles = frozenset({"telecom_event"})

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding:
        """Raises `pydantic.ValidationError` when the evidence text is not an event record."""
        event = TelecomEvent.model_validate_json(evidence.text or "")
        ctx.note(SIMULATED_NOTE)
        run = ctx.prov.start("telecom_events", SIMULATOR, evidence_id=evidence.id)
        payload = {
            "simulated": True,
            "event": event.event,
            "rule": event.rule,
            "phone": event.phone,
            "device_id": event.device_id,
            "risk_score": event.risk_score,
        }
        cite = ctx.prov.artifact(run, "telecom_event", payload, span=event.description).id
        ctx.prov.finish(run, {"rule": event.rule, "risk_score": event.risk_score})
        confidence = rule_confidence(event.rule)
        reason = f"Simulated telecom event: {RULES[event.rule].description}"
        phone = Entity(type="Phone", value=event.phone, raw=event.phone, artifact_id=cite)
        device = Entity(type="Device", value=event.device_id, raw=event.device_id, artifact_id=cite)
        return AgentFinding(
            agent=self.name,
            evidence_id=evidence.id,
            tool_run_ids=[run.id],
            entities=[phone, device],
            relations=[Relation(src=phone, rel="SIM_EVENT", dst=device, artifact_id=cite)],
            signals=[
                Signal(
                    name=f"telecom:{event.rule.lower()}",
                    family="telecom",
                    severity=event.severity,
                    confidence=confidence,
                    detail=reason,
                    artifact_id=cite,
                    subject=event.phone,
                )
            ],
            stage_hints=[
                StageHint(
                    stage="S6_ACCOUNT_TAKEOVER",
                    confidence=confidence,
                    reason=reason,
                    artifact_ids=[cite],
                )
            ],
            summary=f"Simulated {event.event} (KAVACH risk {event.risk_score})",
        )
