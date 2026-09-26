"""The VAJRANEX question set asked about every evidence text (see the jev-decision-layer skill).

Wording rules for Laya: nouls are positive statements (no negations, no questions); the stage
choice keeps to 10 short options because options share a fixed token budget. Changing any text
here changes answers, so bump `QUESTION_SET_VERSION` (it is part of the cache key) and refit
calibration.
"""

from typing import get_args

from app.core.schemas import StageId
from app.decide.types import Choice, Noul, Question, Score

QUESTION_SET_VERSION = "vx-questions-v1"

STAGE_QUESTION_ID = "stage"
FRAUD_RELATED_ID = "is_fraud_related"
INTENSITY_ID = "manipulation_intensity"
BENIGN = "benign"
OTHER = "other"

_STAGE_DESCRIPTIONS: dict[str, str] = {
    "S1_INITIAL_CONTACT": "unsolicited first contact or cold offer",
    "S2_SOCIAL_ENGINEERING": "building trust, urgency, moving to another app",
    "S3_PHISHING_DELIVERY": "sends a suspicious link or file",
    "S4_CREDENTIAL_HARVEST": "asks for OTP, password, card or KYC details",
    "S5_IMPERSONATION": "poses as bank, police, official or relative",
    "S6_ACCOUNT_TAKEOVER": "SIM swap, remote access or account already taken over",
    "S7_FINANCIAL_EXPLOITATION": "demands payment, fee or transfer",
    "S8_MONEY_MOVEMENT": "moves money through other accounts or mules",
    BENIGN: "ordinary message with no fraud",
    OTHER: "fraud that fits none of these",
}
if not set(_STAGE_DESCRIPTIONS) >= set(get_args(StageId)):  # pragma: no cover - import guard
    raise RuntimeError("every StageId needs a stage option")

STAGE = Choice(
    id=STAGE_QUESTION_ID,
    instructions="Which step of a fraud does this message show most clearly?",
    options=_STAGE_DESCRIPTIONS,
)

NOULS: tuple[Noul, ...] = (
    Noul(
        id="urgency",
        instructions="The message pressures the recipient to act immediately or within a short "
        "deadline.",
    ),
    Noul(
        id="requests_otp_or_password",
        instructions="The message asks the recipient to share an OTP, PIN, password or "
        "verification code.",
    ),
    Noul(
        id="requests_payment_or_fee",
        instructions="The message asks the recipient to pay money, a fee, a deposit or a charge.",
    ),
    Noul(
        id="moves_off_platform",
        instructions="The message asks the recipient to continue on another app, phone number "
        "or channel.",
    ),
    Noul(
        id="impersonates_authority",
        instructions="The sender claims to be a bank, police, government office, courier or a "
        "well-known company.",
    ),
    Noul(
        id="unrealistic_offer",
        instructions="The message promises unusually high earnings, prizes, refunds or rewards "
        "for little effort.",
    ),
    Noul(
        id="link_requests_login_or_kyc",
        instructions="The message asks the recipient to open a link to log in, update KYC or "
        "verify an account.",
    ),
    Noul(
        id="threatens_consequence",
        instructions="The message threatens blocking, arrest, fines or other harm unless the "
        "recipient complies.",
    ),
    Noul(id=FRAUD_RELATED_ID, instructions="The message is part of a scam or fraud attempt."),
)

INTENSITY = Score(
    id=INTENSITY_ID,
    instructions="How strongly does the message manipulate the recipient?",
    levels=["no manipulation", "mild persuasion", "strong pressure", "coercion or threats"],
)

QUESTION_SET: tuple[Question, ...] = (STAGE, *NOULS, INTENSITY)
NOUL_IDS: tuple[str, ...] = tuple(noul.id for noul in NOULS)
