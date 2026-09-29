"""Golden negative cases from the trial pack: two genuine bank debit alerts (a synthetic HDFC one
and trial case 14), a genuine interview invite that says "there is no fee", and a Hinglish
family chat (offline, rules).

Each runs in a workspace that already holds an unrelated case naming the same job portal, and
the others. Each must be LOW risk with no payment, credential, threat or coordinated-indicator
claim, no stage reached, no cross-case link and the "no action needed" advice. All messages
are synthetic.
"""

from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel

from app.agents.text_agent import CONTEXT_THRESHOLD
from app.decide.backends.rules_backend import indicator_probabilities
from app.decide.service import build_state
from app.infra.database import create_db_engine
from app.repositories.cases import CaseRepository
from app.repositories.claims import ClaimRepository
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

CASE_DIR = Path(__file__).with_name("benign_trial_pack")
MESSAGES = {p.stem: p.read_text(encoding="utf-8") for p in sorted(CASE_DIR.glob("*.txt"))}
UNRELATED_SAME_PORTAL = (
    "Dear candidate, your Naukri profile matches the Sales Executive opening at Brightway "
    "Retail Pvt Ltd. Interview on Monday at our Thane office. Regards, HR"
)
ABSENT_CLAIMS = {
    "payment_request",
    "credential_request",
    "coordinated_scam_indicators",
    "identifier_reuse",
}


@pytest.mark.parametrize("name", MESSAGES, ids=MESSAGES)
async def test_benign_message_stays_low_and_unlinked(name: str, tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'golden.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        prior = seed_case(session, [UNRELATED_SAME_PORTAL], title="Unrelated")
        await run_pipeline(session, prior)
        for other, text in MESSAGES.items():
            if other != name:
                done = seed_case(session, [text], workspace_id=prior.workspace_id, title=other)
                await run_pipeline(session, done)
        request = seed_case(session, [MESSAGES[name]], workspace_id=prior.workspace_id)
        report = await run_pipeline(session, request)
        claims = {
            c.template_id
            for c in ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
        }
        case = CaseRepository(session).get(request.workspace_id, request.case_id)
    engine.dispose()

    assert report["risk_level"] == "LOW"
    assert not claims & ABSENT_CLAIMS
    assert report["current_stage"] is None
    assert report["reached_stages"] == []
    assert all(i["other_case_ids"] == [] for i in report["identifiers"])
    assert case is not None
    assert case.linked_case_count == 0
    assert report["recommended_actions"][0] == "No fraud indicators in this case need action."
    # No claim template covers threats: below this the text agent records no answer at all.
    threat = indicator_probabilities(build_state(MESSAGES[name]))["threatens_consequence"]
    assert threat < CONTEXT_THRESHOLD
