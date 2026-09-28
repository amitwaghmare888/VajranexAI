"""SIM swap simulation as case evidence (`tools/telecom_sim`, ported from KAVACH).

Each simulated event becomes one `telecom_event` item: its text is the event record's JSON
(hashed like pasted text, so the ingest step verifies it), its metadata says `simulated`, and
its time is the event's own. Nothing is sent to a carrier or any other service.
"""

from sqlmodel import Session

from app.core.clock import Clock
from app.core.errors import NotFound, ValidationFailed
from app.core.hashing import sha256_bytes
from app.core.normalize import normalize_phone
from app.repositories.audit_log import AuditLogRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Evidence
from app.services.auth_service import Principal
from app.tools.telecom_sim import RULES, simulate_sim_swap

S6_REASON = "Simulated SIM swap event: a sign of account takeover"


class TelecomSimulationService:
    def __init__(self, session: Session, clock: Clock) -> None:
        self._session = session
        self._clock = clock
        self._cases = CaseRepository(session)
        self._evidence = EvidenceRepository(session)
        self._audit = AuditLogRepository(session)

    def simulate_sim_swap(
        self, principal: Principal, case_id: str, phone: str, ip: str | None
    ) -> list[Evidence]:
        """Add the four simulated events of a SIM swap on `phone`, starting now; each item is
        audited as a simulated creation.

        Raises:
            NotFound: the case is not in the caller's workspace.
            ValidationFailed: `phone` is not a valid number.
        """
        ws = principal.workspace_id
        case = self._cases.get(ws, case_id)
        if case is None:
            raise NotFound("Case not found")
        number = normalize_phone(phone)
        if number is None:
            raise ValidationFailed("Give a valid phone number, e.g. +91 98765 43210")
        items = []
        for event in simulate_sim_swap(number, self._clock().replace(microsecond=0)):
            text = event.to_text()
            raw = text.encode("utf-8")
            evidence = self._evidence.create(
                workspace_id=ws,
                case_id=case.id,
                kind="telecom_event",
                source_name=f"Simulated: {RULES[event.rule].description}",
                sha256=sha256_bytes(raw),
                content_text=text,
                size_bytes=len(raw),
                mime_type="application/json",
                meta={
                    "origin": "simulated",
                    "simulated": True,
                    "event": event.event,
                    "description": event.description,
                    "stage_hint": {"stage": "S6_ACCOUNT_TAKEOVER", "reason": S6_REASON},
                },
                occurred_at=event.occurred_at,
            )
            self._audit.record(
                action="create",
                target_type="evidence",
                target_id=evidence.id,
                workspace_id=ws,
                actor_user_id=principal.user_id,
                ip=ip,
                detail={"case_id": case.id, "type": "telecom_event", "simulated": True},
            )
            items.append(evidence)
        self._cases.touch(case)
        self._session.commit()
        return items
