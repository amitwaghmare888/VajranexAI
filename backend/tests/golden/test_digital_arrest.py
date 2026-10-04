"""Digital-arrest calls (police or CBI impersonation, a fake arrest, secrecy and a payment) reach
impersonation and payment, in Hindi (Devanagari) and English (QA-01). Offline, rules backend.
All messages are synthetic; the phone and UPI IDs are fake."""

from pathlib import Path

import pytest
from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from app.repositories.claims import ClaimRepository
from tests.helpers import seed_case
from tests.integration.orchestrator.test_pipeline_run import run_pipeline

MESSAGES = {
    "hindi": (
        "मैं मुंबई साइबर क्राइम ब्रांच से इंस्पेक्टर राठौर बोल रहा हूँ। आपके आधार से जुड़े पार्सल में "
        "ड्रग्स मिले हैं, आप डिजिटल अरेस्ट में हैं। वीडियो कॉल से बाहर मत जाइए और किसी को मत "
        "बताइए। जाँच के लिए 50000 रुपये UPI verify.cbi@ybl पर भेजिए। संपर्क +91 87654 32109"
    ),
    "english": (
        "This is Inspector Sharma from Mumbai Cyber Crime Branch. A parcel in your name has drugs "
        "and you are under digital arrest. Stay on this video call and do not tell anyone. Send "
        "Rs 50000 to UPI verify.cbi@ybl for verification. Contact +91 87654 32109"
    ),
}


@pytest.mark.parametrize("language", MESSAGES)
async def test_digital_arrest_reaches_impersonation_and_payment(
    language: str, tmp_path: Path
) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'arrest.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        request = seed_case(session, [MESSAGES[language]])
        report = await run_pipeline(session, request)
        claims = {
            c.template_id
            for c in ClaimRepository(session).list_for_run(request.workspace_id, request.run_id)
        }
    engine.dispose()

    assert report["risk_level"] in ("HIGH", "CRITICAL")
    assert "S5_IMPERSONATION" in report["reached_stages"]
    assert "S7_FINANCIAL_EXPLOITATION" in report["reached_stages"]
    assert report["current_stage"] is not None
    assert report["predicted_next"]
    assert {"payment_request", "coordinated_scam_indicators"} <= claims
