# Adapted from KAVACH by Shlok Shah (github.com/shlokkokk/kavach), used with the author's permission. Re-implemented in Python for VAJRANEX AI.  # noqa: E501
"""Rule-based scam pattern scan (KAVACH `ai.service.js` fallback heuristics, ported).

The first twelve patterns, their weights and severities, the 0 to 100 score (sum of weights,
capped) and the SCAM / SUSPICIOUS / LEGITIMATE cut-offs (60 and 30) follow KAVACH. VAJRANEX adds
Hinglish and Hindi patterns and OTP, KYC and authority patterns, maps every pattern to an
indicator and a fraud stage, and keeps the exact matched phrase so each hit can be cited.
"""

import re
from dataclasses import dataclass

from app.core.schemas import Severity, StageId
from app.tools.negation import is_negated

SCAM_THRESHOLD = 60
SUSPICIOUS_THRESHOLD = 30
MAX_SCORE = 100

# Request indicators that a negation cancels ("there is no fee", "do not share your OTP").
NEGATABLE_INDICATORS = frozenset({"payment_request", "credential_request"})


@dataclass(frozen=True, slots=True)
class ScamPattern:
    id: str
    regex: re.Pattern[str]
    reason: str
    severity: Severity
    weight: int
    indicator: str
    stage: StageId | None


def _p(
    pid: str,
    regex: str,
    reason: str,
    severity: Severity,
    weight: int,
    indicator: str,
    stage: StageId | None,
) -> ScamPattern:
    return ScamPattern(
        pid, re.compile(regex, re.IGNORECASE), reason, severity, weight, indicator, stage
    )


PATTERNS: tuple[ScamPattern, ...] = (
    # --- KAVACH (ported as written) ---
    _p(
        "upfront_payment",
        r"(?:pay|send|transfer|deposit)\s*(?:₹|rs\.?|inr)?\s*\d+",
        "Asks for money up front, a signature of recruitment fraud.",
        "HIGH",
        25,
        "payment_request",
        "S7_FINANCIAL_EXPLOITATION",
    ),
    _p(
        "no_experience_or_interview",
        r"no\s+(?:experience|interview)\s+(?:required|needed)",
        "Promises a well-paid role with no experience or interview.",
        "HIGH",
        20,
        "unrealistic_offer",
        "S1_INITIAL_CONTACT",
    ),
    _p(
        "unrealistic_salary",
        r"(?:₹|rs\.?)\s*\d{2,3},?\d{3}\s*(?:/\s*month|per\s*month|monthly)",
        "Unrealistic salary for entry-level work.",
        "HIGH",
        15,
        "unrealistic_offer",
        "S1_INITIAL_CONTACT",
    ),
    _p(
        "registration_fee",
        r"registration\s+fee",
        "Legitimate employers never charge a registration fee.",
        "HIGH",
        25,
        "payment_request",
        "S7_FINANCIAL_EXPLOITATION",
    ),
    _p(
        "whatsapp_only",
        r"whatsapp\s*(?:us|me|now|immediately)",
        "Moves the conversation to WhatsApp instead of official channels.",
        "MEDIUM",
        10,
        "off_platform",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "limited_slots",
        r"limited\s+(?:seats?|slots?|vacancy)",
        "Creates artificial scarcity to force a quick decision.",
        "MEDIUM",
        10,
        "urgency",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "free_email_domain",
        r"(?:gmail|yahoo|hotmail)\.com",
        "A company that uses a free email service instead of its own domain.",
        "MEDIUM",
        10,
        "impersonation",
        None,
    ),
    _p(
        "work_from_home",
        r"work\s*from\s*home",
        "Generic work-from-home offer, common bait for task scams.",
        "LOW",
        5,
        "unrealistic_offer",
        "S1_INITIAL_CONTACT",
    ),
    _p(
        "congratulations",
        r"congratulations",
        "Unsolicited congratulations for a role not applied for.",
        "MEDIUM",
        10,
        "unsolicited_contact",
        "S1_INITIAL_CONTACT",
    ),
    _p(
        "interview_waived",
        r"interview\s+waived",
        "Waived interview: legitimate employers assess candidates.",
        "HIGH",
        15,
        "unrealistic_offer",
        "S1_INITIAL_CONTACT",
    ),
    _p(
        "upi_payment",
        r"(?:gpay|phonepe|paytm|upi)\s*(?:to|@)",
        "Payment through a consumer UPI app, not a company account.",
        "HIGH",
        20,
        "payment_request",
        "S7_FINANCIAL_EXPLOITATION",
    ),
    _p(
        "selected_for",
        r"selected\s+(?:for|as)",
        "Announces a selection without any application or interview.",
        "MEDIUM",
        10,
        "unsolicited_contact",
        "S1_INITIAL_CONTACT",
    ),
    # --- VAJRANEX additions: Hinglish ---
    _p(
        "hinglish_payment",
        r"(?:fees?|paise|payment|rupaye|₹\s?\d[\d,]*)\W+(?:\w+\W+){0,4}?"
        r"(?:bhejo|bhej do|jama karo|bharo|pay karo|transfer karo)",
        "Asks for money in Hinglish (send, deposit or pay the fee).",
        "HIGH",
        25,
        "payment_request",
        "S7_FINANCIAL_EXPLOITATION",
    ),
    # --- VAJRANEX additions: English pressure and channel moves ---
    _p(
        "english_urgency",
        r"\b(?:within\s+\d+\s*(?:hours?|hrs?|minutes?|mins?)|urgent(?:ly)?|immediately|"
        r"today\s+only|before\s+(?:today|tonight|midnight)|last\s+date)\b",
        "Pressure to act within a deadline.",
        "MEDIUM",
        10,
        "urgency",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "english_off_platform",
        r"\b(?:contact|message|call|ping|text|reach|join)\s+(?:\w+\s+){0,3}?on\s+"
        r"(?:whats\s?app|telegram)\b",
        "Moves the conversation to WhatsApp or Telegram.",
        "MEDIUM",
        10,
        "off_platform",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "hinglish_off_platform",
        r"(?:whats\s?app|telegram)\s*(?:pe|par)?\s*"
        r"(?:karo|message karo|baat karo|contact karo|join karo)",
        "Moves the conversation to WhatsApp or Telegram (Hinglish).",
        "MEDIUM",
        10,
        "off_platform",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "hinglish_urgency",
        r"\b(?:turant|jaldi|aaj hi|sirf aaj|abhi confirm)\b",
        "Pressure to act immediately (Hinglish).",
        "MEDIUM",
        10,
        "urgency",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "hinglish_easy_money",
        r"\b(?:ghar baithe|(?:daily|roz|rozana)\W+(?:\w+\W+){0,4}?(?:kamao|kamaye|kamaiye))",
        "Promises easy daily earnings from home (Hinglish).",
        "HIGH",
        15,
        "unrealistic_offer",
        "S1_INITIAL_CONTACT",
    ),
    _p(
        "hinglish_selection",
        r"\b(?:aapka|apka)\s+(?:selection|chayan)\s+(?:ho gaya|hua)",
        "Announces a selection nobody applied for (Hinglish).",
        "MEDIUM",
        10,
        "unsolicited_contact",
        "S1_INITIAL_CONTACT",
    ),
    # --- VAJRANEX additions: Hindi ---
    _p(
        "hindi_payment",
        r"(?:शुल्क|फीस|पैसे|भुगतान|रुपये)\s*(?:\S+\s+){0,3}?(?:भेजें|भेजो|भेजिए|जमा करें|करें)",
        "Asks for money (Hindi).",
        "HIGH",
        25,
        "payment_request",
        "S7_FINANCIAL_EXPLOITATION",
    ),
    _p(
        "hindi_urgency",
        r"तुरंत|जल्दी|आज ही",
        "Pressure to act immediately (Hindi).",
        "MEDIUM",
        10,
        "urgency",
        "S2_SOCIAL_ENGINEERING",
    ),
    _p(
        "hindi_job_bait",
        r"घर बैठे|कमाएं|कमाइए",
        "Promises easy earnings from home (Hindi).",
        "MEDIUM",
        10,
        "unrealistic_offer",
        "S1_INITIAL_CONTACT",
    ),
    # --- VAJRANEX additions: credentials and authority ---
    _p(
        "otp_request",
        r"\b(?:share|send|tell|batao|bata do|bhejo)\W+(?:\w+\W+){0,3}?(?:otp|pin|password|cvv)\b"
        # Hinglish order: "OTP bata do"; a "mat"/"na"/"nahi" in between means "do not".
        r"|\b(?:otp|pin|password|cvv)\W+(?:(?!mat\b|na\b|nahi\b)\w+\W+){0,3}?"
        r"(?:batao|bata do|bhejo|bhej do|share karo|send karo)\b",
        "Asks for an OTP, PIN or password.",
        "CRITICAL",
        25,
        "credential_request",
        "S4_CREDENTIAL_HARVEST",
    ),
    _p(
        "kyc_update",
        r"\b(?:kyc|pan|aadhaar)\W+(?:\w+\W+){0,3}?(?:update|verify|expire[sd]?|link)",
        "Asks to update or verify KYC details, a common phishing lure.",
        "HIGH",
        20,
        "credential_request",
        "S4_CREDENTIAL_HARVEST",
    ),
    _p(
        "authority_claim",
        r"\b(?:rbi|reserve bank|police|cbi|customs|income tax|cyber cell)\b",
        "Invokes an authority to intimidate or gain trust.",
        "MEDIUM",
        10,
        "impersonation",
        "S5_IMPERSONATION",
    ),
    _p(
        "hindi_authority_claim",
        r"पुलिस|सीबीआई|आरबीआई|कस्टम|इंस्पेक्टर|क्राइम ब्रांच|साइबर क्राइम|नारकोटिक्स",
        "Invokes an authority to intimidate or gain trust (Hindi).",
        "MEDIUM",
        10,
        "impersonation",
        "S5_IMPERSONATION",
    ),
    _p(
        "digital_arrest",
        r"\bdigital\s+arrest\b|डिजिटल\s+(?:अरेस्ट|गिरफ्तारी)",
        "Claims the victim is under 'digital arrest'; no agency arrests anyone over a call.",
        "HIGH",
        25,
        "impersonation",
        "S5_IMPERSONATION",
    ),
)

# A fee or payment demand is also a social-engineering step (fraud-stage-prediction skill: S2
# typical evidence is "urgency words, off-platform move, fee request"), so those patterns hint
# both S2 and their own stage.
EXTRA_STAGES: dict[str, tuple[StageId, ...]] = {"payment_request": ("S2_SOCIAL_ENGINEERING",)}


def stages_of(pattern: ScamPattern) -> tuple[StageId, ...]:
    """Every stage a match of `pattern` is evidence for (primary stage first)."""
    primary: tuple[StageId, ...] = (pattern.stage,) if pattern.stage else ()
    return primary + EXTRA_STAGES.get(pattern.indicator, ())


_COMPANY_RE = re.compile(
    r"(?:at|for|with|company[:\s]+)\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*\s+"
    r"(?:Pvt\.?\s*Ltd\.?|Inc\.?|Corp\.?|LLC|Limited|LLP))"
)


@dataclass(frozen=True, slots=True)
class PatternMatch:
    pattern: ScamPattern
    phrase: str  # verbatim span from the text
    start: int
    end: int


def scan(text: str) -> list[PatternMatch]:
    """First match of each pattern, in pattern order (KAVACH counts each pattern once).

    For payment and credential patterns the first match that is not negated counts, so
    "No registration fee. Pay 499 to confirm" still matches on "Pay 499".
    """
    matches = []
    for pattern in PATTERNS:
        negatable = pattern.indicator in NEGATABLE_INDICATORS
        for found in pattern.regex.finditer(text):
            if negatable and is_negated(text, found.start(), found.end()):
                continue
            matches.append(PatternMatch(pattern, found.group(0), found.start(), found.end()))
            break
    return matches


def scam_score(matches: list[PatternMatch]) -> int:
    """KAVACH score: sum of pattern weights, capped at 100."""
    return min(MAX_SCORE, sum(m.pattern.weight for m in matches))


def verdict(score: int) -> str:
    if score >= SCAM_THRESHOLD:
        return "SCAM"
    return "SUSPICIOUS" if score >= SUSPICIOUS_THRESHOLD else "LEGITIMATE"


def company_mention(text: str) -> tuple[str, int, int] | None:
    """KAVACH company heuristic: "for Acme Solutions Pvt Ltd" -> (name, start, end)."""
    found = _COMPANY_RE.search(text)
    if not found:
        return None
    name = found.group(1).strip().rstrip(".")
    return name, found.start(1), found.start(1) + len(name)
