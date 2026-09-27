"""A fee-request job message reaches social engineering and financial exploitation (A0b)."""

from pathlib import Path

from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

# Synthetic; the phone and UPI ID are fake.
MESSAGE = (
    "Congratulations! You are selected for Data Entry job at Amazon. Salary 45000 per month, "
    "work from home. To confirm your joining, pay a registration fee of Rs 1999 to UPI "
    "amazonhr@ybl within 24 hours. Contact HR on WhatsApp +91 91234 56789."
)


async def test_fee_request_reaches_every_stage_it_shows(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'fee.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        report = await run_pipeline(session, seed_case(session, [MESSAGE]))
    engine.dispose()

    assert report["reached_stages"] == [
        "S1_INITIAL_CONTACT",
        "S2_SOCIAL_ENGINEERING",
        "S7_FINANCIAL_EXPLOITATION",
    ]
    assert report["current_stage"]["id"] == "S7_FINANCIAL_EXPLOITATION"
    # The payment claim is INFERRED (keyword evidence only): 0.6 x 0.90 = 0.54.
    assert report["current_stage"]["confidence"] == 0.54
    stages = {s["id"]: s for s in report["stages"]}
    assert all(stages[s]["reached"] for s in report["reached_stages"])
    assert (
        "Legitimate employers never charge a registration fee."
        in (stages["S2_SOCIAL_ENGINEERING"]["reasons"])
    )
    # Reached stages are never predicted as "next"; probabilities stay at or below 0.90.
    predicted = [p["id"] for p in report["predicted_next"]]
    assert not set(predicted) & set(report["reached_stages"])
    assert all(p["probability"] <= 0.9 for p in report["predicted_next"])
