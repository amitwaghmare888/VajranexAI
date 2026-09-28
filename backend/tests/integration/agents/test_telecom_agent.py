"""Telecom agent on a simulated event record."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlmodel import Session, SQLModel

from app.agents.base import AgentContext
from app.agents.telecom_agent import SIMULATED_NOTE, TelecomAgent
from app.core.schemas import AgentFinding, EvidenceItem
from app.infra.database import create_db_engine
from app.orchestrator.provenance import Provenance
from app.repositories.evidence import EvidenceRepository
from app.tools.telecom_sim import simulate_sim_swap
from tests.helpers import fake_llm, rules_decisions, seed_case

OTP_FLOOD = simulate_sim_swap("+919812345678", datetime(2026, 9, 28, 4, 30, tzinfo=UTC))[3]


async def _analyse(tmp_path: Path, text: str) -> tuple[AgentFinding, list[str]]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'telecom.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        request = seed_case(session, [text])
        row = EvidenceRepository(session).list_for_case(request.workspace_id, request.case_id)[0]
        evidence = EvidenceItem(
            id=row.id, case_id=row.case_id, kind="telecom_event", sha256=row.sha256,
            source_name=row.source_name, text=text,
        )  # fmt: skip
        ctx = AgentContext(session, Provenance(session, request), fake_llm(None), rules_decisions())
        try:
            return await TelecomAgent().run(evidence, ctx), ctx.notes
        finally:
            engine.dispose()


async def test_an_otp_flood_is_a_telecom_signal_hinting_account_takeover(tmp_path: Path) -> None:
    finding, notes = await _analyse(tmp_path, OTP_FLOOD.to_text())

    [signal] = finding.signals
    assert (signal.name, signal.family, signal.severity, signal.confidence) == (
        "telecom:rapid_otp_request", "telecom", "CRITICAL", 0.8
    )  # fmt: skip
    [hint] = finding.stage_hints
    assert (hint.stage, hint.confidence) == ("S6_ACCOUNT_TAKEOVER", 0.8)
    [relation] = finding.relations
    assert (relation.src.value, relation.rel, relation.dst.value) == (
        "+919812345678", "SIM_EVENT", OTP_FLOOD.device_id
    )  # fmt: skip
    assert relation.artifact_id == signal.artifact_id
    assert notes == [SIMULATED_NOTE]


async def test_text_that_is_not_an_event_record_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        await _analyse(tmp_path, '{"simulated": true, "event": "SIM_CHANGE_DETECTED"}')
