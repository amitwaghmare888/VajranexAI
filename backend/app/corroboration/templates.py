"""Claim templates as data (provenance-claims skill): a new claim type needs no engine change.

A signal template collects every signal whose `name` starts with one of `signal_prefixes`.
MITRE ATT&CK IDs are reference vocabulary, not a claim that ATT&CK defines these fraud steps.
"""

from dataclasses import dataclass
from typing import Literal

from app.core.schemas import StageId

TemplateKind = Literal["accusatory", "context"]


@dataclass(frozen=True, slots=True)
class SignalTemplate:
    id: str
    statement: str
    signal_prefixes: tuple[str, ...]
    stage: StageId | None = None
    mitre_ids: tuple[str, ...] = ()
    kind: TemplateKind = "accusatory"


SIGNAL_TEMPLATES: tuple[SignalTemplate, ...] = (
    SignalTemplate(
        id="coordinated_scam_indicators",
        statement="Message shows coordinated scam indicators",
        signal_prefixes=("pattern:", "decide:is_fraud_related", "llm:"),
        mitre_ids=("T1566",),  # Phishing
    ),
    SignalTemplate(
        id="payment_request",
        statement="Message requests a payment or fee",
        signal_prefixes=(
            "pattern:upfront_payment",
            "pattern:registration_fee",
            "pattern:upi_payment",
            "pattern:hinglish_payment",
            "pattern:hindi_payment",
            "decide:requests_payment_or_fee",
            "llm:payment_request",
        ),
        stage="S7_FINANCIAL_EXPLOITATION",
        mitre_ids=("T1657",),  # Financial Theft
    ),
    SignalTemplate(
        id="credential_request",
        statement="Message requests credentials, an OTP or KYC details",
        signal_prefixes=(
            "pattern:otp_request",
            "pattern:kyc_update",
            "decide:requests_otp_or_password",
            "decide:link_requests_login_or_kyc",
            "llm:credential_request",
        ),
        stage="S4_CREDENTIAL_HARVEST",
        mitre_ids=("T1598", "T1111"),  # Phishing for Information, MFA Interception
    ),
)

DOCUMENT_TEMPLATE = SignalTemplate(
    id="document_anomaly",
    statement="Document metadata shows signs of editing or generation",
    signal_prefixes=("document:",),
    kind="context",  # explains how a document was made; it does not accuse on its own
)
SIGNAL_TEMPLATES = (*SIGNAL_TEMPLATES, DOCUMENT_TEMPLATE)

# Graph and entity templates (statement formats filled per item).
IDENTIFIER_REUSE_ID = "identifier_reuse"
IDENTIFIER_REUSE_STATEMENT = "{type} {label} also appears in {n} other case(s)"
ORGANIZATION_CLAIM_ID = "organization_named"
ORGANIZATION_CLAIM_STATEMENT = "Message names the organisation {label}"
