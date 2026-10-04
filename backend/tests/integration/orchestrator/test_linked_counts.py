"""Linked-case counts stay current on earlier cases when a later case links to them (QA-03).
Synthetic messages; the phone and UPI ID are fake."""

from pathlib import Path

from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from app.repositories.cases import CaseRepository
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

FIRST = "Registration fee Rs 1999 bhejo UPI hr.technova@okaxis pe. WhatsApp +91 98765 43210"
SECOND = "Transfer the joining fee to UPI hr.technova@okaxis now. Call +91 98765 43210"
THIRD = "Send the security deposit today. Confirm on WhatsApp +91 98765 43210"


async def test_earlier_cases_count_the_cases_linked_after_them(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'linked.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        first = seed_case(session, [FIRST])
        await run_pipeline(session, first)
        second = seed_case(session, [SECOND], workspace_id=first.workspace_id)
        await run_pipeline(session, second)
        third = seed_case(session, [THIRD], workspace_id=first.workspace_id)
        await run_pipeline(session, third)
        cases = CaseRepository(session)
        counts = [
            getattr(cases.get(first.workspace_id, r.case_id), "linked_case_count", None)
            for r in (first, second, third)
        ]
    engine.dispose()

    assert counts == [2, 2, 2]
