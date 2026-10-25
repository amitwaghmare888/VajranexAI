"""Claim templates as data (provenance-claims skill): a new claim type needs no engine change.

A signal template collects every signal whose `name` starts with one of `signal_prefixes`, and
those starting with one of `strong_prefixes` only at `SIGNAL_STRENGTH` or more. A `per_subject`
template makes one claim per signal subject (a link), so signals about different
links never corroborate each other; `anchor_prefixes`, when set, must match at least one signal.
MITRE ATT&CK IDs are reference vocabulary, not a claim that ATT&CK defines these fraud steps.
"""

from dataclasses import dataclass
from typing import Literal

from app.core.schemas import StageId

TemplateKind = Literal["accusatory", "context"]
# The decision layer's signal band (jev-decision-layer skill; text_agent.SIGNAL_THRESHOLD).
SIGNAL_STRENGTH = 0.75


@dataclass(frozen=True, slots=True)
class SignalTemplate:
    id: str
    statement: str
    signal_prefixes: tuple[str, ...]
    stage: StageId | None = None
    mitre_ids: tuple[str, ...] = ()
    kind: TemplateKind = "accusatory"
    per_subject: bool = False  # statement has a {subject} placeholder
    anchor_prefixes: tuple[str, ...] = ()
    strong_prefixes: tuple[str, ...] = ()


SIGNAL_TEMPLATES: tuple[SignalTemplate, ...] = (
    SignalTemplate(
        id="coordinated_scam_indicators",
        statement="Message shows coordinated scam indicators",
        signal_prefixes=("pattern:", "decide:is_fraud_related", "llm:"),
        # EVAL-1 (docs/EVALUATION.md, section 7.4): the decision-layer indicators with no
        # template of their own. Impersonation and urgency are left out: genuine bank and
        # courier alerts show both.
        strong_prefixes=(
            "decide:threatens_consequence",
            "decide:moves_off_platform",
            "decide:unrealistic_offer",
        ),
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
    SignalTemplate(
        id="malicious_link",
        statement="Link is a known malicious or phishing URL: {subject}",
        # Threat-intel sources are one family each; the local heuristics are one more.
        signal_prefixes=("ti_url:", "url:"),
        stage="S3_PHISHING_DELIVERY",
        mitre_ids=("T1566",),  # Phishing
        per_subject=True,
        # "Known" needs a threat-intel verdict; heuristics alone only corroborate.
        anchor_prefixes=("ti_url:",),
    ),
    SignalTemplate(
        id="sim_swap",
        statement="Possible SIM swap on the victim's number",
        # Telecom events are one family (and simulated), so this is at most INFERRED.
        signal_prefixes=("telecom:",),
        stage="S6_ACCOUNT_TAKEOVER",
        mitre_ids=("T1451",),  # SIM Card Swap (ATT&CK for Mobile)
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
IDENTIFIER_REUSE_STATEMENT = "{type} {label} also appears in {cases}"
# An identifier an investigator put on the workspace watchlist, found again in this case.
WATCHLIST_CLAIM_ID = "watchlist_match"
WATCHLIST_CLAIM_STATEMENT = "{type} {label} is on the watchlist as {status}"
ORGANIZATION_CLAIM_ID = "organization_named"
ORGANIZATION_CLAIM_STATEMENT = "Message names the organisation {label}"
# A brand look-alike domain (url_heuristic) plus the evidence naming that brand.
LOOKALIKE_CLAIM_ID = "brand_lookalike"
LOOKALIKE_CLAIM_STATEMENT = "Lookalike domain impersonates a brand: {domain} imitates {brand}"
LOOKALIKE_STAGE: StageId = "S5_IMPERSONATION"
# Acquire Infrastructure: Domains; Impersonation.
LOOKALIKE_MITRE_IDS = ("T1583.001", "T1656")
