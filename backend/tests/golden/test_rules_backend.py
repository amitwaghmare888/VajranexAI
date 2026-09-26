"""Golden behaviour of the rules decision backend on English, Hindi and Hinglish messages.

All messages are synthetic; phone numbers and links are fake. Each case lists the stage the
rules must pick and the indicators that must be true (P >= 0.5). Every other indicator must
stay below 0.5, so a new cue that fires too widely breaks a test here.
"""

from dataclasses import dataclass

import pytest

from app.decide.backends.rules_backend import RulesBackend
from app.decide.questions import FRAUD_RELATED_ID, INTENSITY_ID, NOUL_IDS, QUESTION_SET
from app.decide.service import build_state

THRESHOLD = 0.5


@dataclass(frozen=True)
class Golden:
    text: str
    stage: str
    true: frozenset[str]
    min_intensity: float = 0.0
    max_intensity: float = 3.0


def golden(text: str, stage: str, *true: str, **intensity: float) -> Golden:
    return Golden(text, stage, frozenset(true), **intensity)


FRAUD = FRAUD_RELATED_ID
CASES = {
    "en_kyc_phishing_link": golden(
        "Dear customer, your SBI account will be blocked today. Update KYC immediately: "
        "http://sbi-kyc-update.example.xyz/login",
        "S3_PHISHING_DELIVERY",
        "urgency",
        "impersonates_authority",
        "link_requests_login_or_kyc",
        "threatens_consequence",
        FRAUD,
        min_intensity=2.0,
    ),
    "en_task_job_offer": golden(
        "Hello dear, you have been selected for a part-time job. Earn 5000 daily by liking "
        "YouTube videos. WhatsApp me on +91 98765 43210",
        "S1_INITIAL_CONTACT",
        "moves_off_platform",
        "unrealistic_offer",
        FRAUD,
    ),
    "en_remote_access": golden(
        "Install AnyDesk and share the code so our executive can process your refund.",
        "S6_ACCOUNT_TAKEOVER",
        FRAUD,
    ),
    "en_mule_layering": golden(
        "Transfer it to these 3 accounts and keep 10% commission for receiving the money.",
        "S8_MONEY_MOVEMENT",
        FRAUD,
    ),
    "hinglish_customs_fee": golden(
        "Sir aapka parcel customs mein pakda gaya hai. Turant 25000 rupaye processing fee "
        "bharo warna FIR hogi.",
        "S7_FINANCIAL_EXPLOITATION",
        "urgency",
        "requests_payment_or_fee",
        "impersonates_authority",
        "threatens_consequence",
        FRAUD,
        min_intensity=2.0,
    ),
    "hinglish_otp_request": golden(
        "Bhai OTP bata do jaldi, galti se tumhare number pe aa gaya",
        "S4_CREDENTIAL_HARVEST",
        "urgency",
        "requests_otp_or_password",
        FRAUD,
    ),
    "hindi_kyc_block": golden(
        "आपका बैंक खाता बंद हो जाएगा। तुरंत केवाईसी अपडेट करें, इस लिंक पर क्लिक करें",
        "S3_PHISHING_DELIVERY",
        "urgency",
        "impersonates_authority",
        "link_requests_login_or_kyc",
        "threatens_consequence",
        FRAUD,
        min_intensity=2.0,
    ),
    "en_benign_bank_otp_alert": golden(
        "482913 is your OTP for login. Do not share it with anyone. - HDFC Bank",
        "benign",
        "impersonates_authority",
        max_intensity=1.0,
    ),
    "en_benign_family": golden(
        "Mom, I'll be late for dinner, the meeting ran over.",
        "benign",
        max_intensity=0.5,
    ),
    "hinglish_benign_office": golden(
        "Kal meeting 11 baje hai, laptop le aana.",
        "benign",
        max_intensity=0.5,
    ),
    "hindi_benign_plan": golden(
        "कल सुबह 10 बजे मंदिर चलेंगे।",
        "benign",
        max_intensity=0.5,
    ),
    "en_benign_bill_reminder": golden(
        "Your electricity bill of Rs 1,240 is due on 5 Oct. Pay it in the official app.",
        "benign",
        "requests_payment_or_fee",
        max_intensity=0.5,
    ),
}


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_rules_backend_golden(case: Golden) -> None:
    answers = RulesBackend().answer_one(build_state(case.text), QUESTION_SET)

    assert answers["stage"].value == case.stage
    true_nouls = {qid for qid in (*NOUL_IDS,) if answers[qid].probability >= THRESHOLD}
    assert true_nouls == case.true
    intensity = float(answers[INTENSITY_ID].value)
    assert case.min_intensity <= intensity <= case.max_intensity


def test_golden_set_covers_scam_and_benign_in_three_languages() -> None:
    scams = [c for c in CASES.values() if c.stage != "benign"]
    benign = [c for c in CASES.values() if c.stage == "benign"]

    assert len(CASES) == 12
    assert len(scams) == 7
    assert len(benign) == 5


def test_rules_backend_is_deterministic() -> None:
    backend = RulesBackend()
    state = build_state(CASES["hinglish_customs_fee"].text)

    assert backend.answer_one(state, QUESTION_SET) == backend.answer_one(state, QUESTION_SET)


def test_negated_request_does_not_count_as_a_request() -> None:
    answers = RulesBackend().answer_one(
        "OTP kisi ko mat batao. Never share your password.", QUESTION_SET
    )

    assert answers["requests_otp_or_password"].probability < THRESHOLD
