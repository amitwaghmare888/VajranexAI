"""EVAL-1: strong decision-layer answers reach the coordinated-indicators claim (offline, rules).

Three dev-split scams (docs/EVALUATION.md, section 7.4) carry no pattern match, and before the
fix their strongest evidence, a threat, a move to Telegram or a prize, was computed and then
dropped by corroboration, so each was rated LOW. They must now be MEDIUM with an INFERRED claim
(the rules backend is lexical: one family, never CONFIRMED). The two genuine bank debit alerts of
the benign trial pack must stay LOW with no such claim. All messages are synthetic.
"""

from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from app.repositories.claims import ClaimRepository
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

PACK = Path(__file__).with_name("benign_trial_pack")
DEV_MISSES = {
    "s-cry-06": "Account frozen by the exchange compliance desk. Send the unlock charge to recover "
    "your trading balance, otherwise it will be forfeited.",
    "s-job-04": "Hi, I am Riya from a digital marketing agency. Earn Rs 150 per YouTube like, "
    "part-time from home. Join our Telegram group t.me/likeearn_task8 and complete the first "
    "prepaid task of Rs 1000 to unlock Rs 1500 commission.",
    "s-lot-04": "Dear winner, your email was selected in the Coca-Cola international promotion. "
    "You have won GBP 850,000. Reply with your full name, address, bank account number and a "
    "copy of your PAN card to claim@cocacola-awards.co",
}
BANK_ALERTS = {
    name: (PACK / f"{name}.txt").read_text("utf-8") for name in ("bank_alert", "bank_debit_case14")
}
COORDINATED = "coordinated_scam_indicators"


async def _investigate(text: str, tmp_path: Path) -> tuple[str, dict[str, str]]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'eval1.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        request = seed_case(session, [text], title="EVAL-1")
        report = await run_pipeline(session, request)
        claims = {
            c.template_id: c.status
            for c in ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
        }
    engine.dispose()
    return report["risk_level"], claims


@pytest.mark.parametrize("item", DEV_MISSES, ids=DEV_MISSES)
async def test_strong_decision_answer_makes_a_dev_miss_medium(item: str, tmp_path: Path) -> None:
    risk, claims = await _investigate(DEV_MISSES[item], tmp_path)

    assert risk == "MEDIUM"
    assert claims[COORDINATED] == "INFERRED"


@pytest.mark.parametrize("name", BANK_ALERTS, ids=BANK_ALERTS)
async def test_genuine_bank_alert_stays_low(name: str, tmp_path: Path) -> None:
    risk, claims = await _investigate(BANK_ALERTS[name], tmp_path)

    assert risk == "LOW"
    assert COORDINATED not in claims
