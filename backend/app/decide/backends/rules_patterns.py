"""Keyword and regex evidence for the rules decision backend (English, Hinglish and Hindi).

Each pattern carries a weight: the probability that the statement is true given only that this
pattern matched. Matches combine with noisy-OR, p = 1 - prod(1 - w), starting from `PRIOR`.
`negatable` patterns ignore matches that are negated in their clause ("do not share your OTP",
"there is no fee", "koi fee nahi"); the window is in `app.tools.negation`. Weights are hand-set
starting points, to be tuned on the dev split like Laya's calibration; they are not measured
values.

Text reaching these patterns is already PII-masked, so identifiers appear as `<PHONE_1>` etc.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Cue:
    pattern: re.Pattern[str]
    weight: float
    negatable: bool = False


def cue(regex: str, weight: float, *, negatable: bool = False) -> Cue:
    return Cue(re.compile(regex, re.IGNORECASE), weight, negatable)


PRIOR = 0.03  # probability of any statement before any cue matches

_SHARE = (
    r"(?:share|send|tell|forward|give|provide|enter|type|"
    r"batao|batayein|bata do|bhejo|bhej do|de do|dijiye)"
)
_CREDENTIAL_WORDS = (
    r"(?:otp|one[- ]time password|verification code|pin|mpin|upi pin|cvv|password|passcode)"
)

NOUL_CUES: dict[str, tuple[Cue, ...]] = {
    "urgency": (
        cue(
            r"\b(?:urgent(?:ly)?|immediately|right now|asap|last chance|today itself|"
            r"within \d+\s*(?:minutes?|mins?|hours?|hrs?)|expires? (?:today|soon|in))\b",
            0.8,
        ),
        cue(r"\b(?:turant|jaldi|fauran|abhi ke abhi|aaj hi|der mat karo|time kam hai)\b", 0.8),
        cue(r"तुरंत|जल्दी|फौरन|अभी तुरंत|आज ही", 0.8),
    ),
    "requests_otp_or_password": (
        cue(rf"\b{_SHARE}\W+(?:\w+\W+){{0,4}}?{_CREDENTIAL_WORDS}\b", 0.92, negatable=True),
        cue(rf"\b{_CREDENTIAL_WORDS}\W+(?:\w+\W+){{0,4}}?{_SHARE}\b", 0.88, negatable=True),
        cue(
            r"(?:ओटीपी|पासवर्ड|पिन)\W+(?:\S+\s+){0,3}?(?:बताएं|बताइए|बताओ|भेजें|भेजो|शेयर)",
            0.9,
            negatable=True,
        ),
        # A bare mention, e.g. a genuine OTP alert; "never asks for your OTP" is none at all.
        cue(rf"\b{_CREDENTIAL_WORDS}\b", 0.15, negatable=True),
    ),
    "requests_payment_or_fee": (
        cue(
            r"\b(?:pay|payment|deposit|processing fee|registration fee|security deposit|"
            r"fees?|charges?|send money|transfer (?:the )?(?:amount|money))\b",
            0.6,
            negatable=True,
        ),
        # An amount, unless it reports a finished transaction ("Rs 2,500 has been debited") or
        # a balance ("Avl Bal Rs 18,240.55").
        cue(
            r"(?<!bal )(?<!bal: )(?<!bal\. )(?<!balance )(?<!balance: )"
            r"(?:rs\.?|inr|₹)\s?\d[\d,]*(?:\.\d+)?(?!\d|[.,]\d|\s+(?:has\s+been\s+|was\s+|is\s+)?"
            r"(?:debited|credited|received|spent|refunded))",
            0.45,
        ),
        cue(
            r"\b(?:paise|paisa|rupaye|jama karo|fees? bharo|payment karo|transfer karo)\b",
            0.7,
            negatable=True,
        ),
        cue(r"भुगतान|शुल्क|पैसे भेज|जमा करें|रुपये", 0.7, negatable=True),
        cue(r"<UPI_\d+>|<ACCOUNT_\d+>", 0.35),
    ),
    "moves_off_platform": (
        cue(
            r"\b(?:whats\s?app|telegram|signal app|(?:call|contact|message|text|ping) "
            r"(?:me|us) (?:on|at)|add me on|dm me|join (?:this|our|the) (?:group|channel))\b",
            0.8,
        ),
        cue(r"\b(?:whatsapp karo|call karo|message karo|telegram pe|is number pe)\b", 0.8),
        cue(r"व्हाट्सएप|टेलीग्राम|इस नंबर पर", 0.8),
    ),
    "impersonates_authority": (
        cue(
            r"\b(?:bank|sbi|hdfc|icici|axis|rbi|reserve bank|police|cyber cell|cbi|customs|"
            r"income tax|trai|court|government|govt|ministry|fedex|dhl|bluedart|amazon|"
            r"flipkart|paytm|phonepe|electricity (?:board|department)|customer care)\b",
            0.55,
        ),
        cue(r"\b(?:officer|inspector|department|calling from|this is .{0,20} from)\b", 0.5),
        # Digital-arrest calls name a police unit or agency rather than "police".
        cue(r"\b(?:cyber crime|crime branch|narcotics|ncb|enforcement directorate)\b", 0.6),
        cue(r"बैंक|पुलिस|सरकार|आरबीआई|सीबीआई|कस्टम|अधिकारी", 0.6),
        cue(r"इंस्पेक्टर|क्राइम ब्रांच|साइबर क्राइम|नारकोटिक्स|थाने", 0.6),
    ),
    "unrealistic_offer": (
        cue(
            r"\b(?:earn|income|salary|profit|returns?|kamao|kamaye)\b.{0,40}"
            r"(?:daily|per day|per week|weekly|guaranteed|\d+\s?%|lakh|\d{4,})",
            0.8,
        ),
        cue(
            r"\b(?:lottery|jackpot|you have won|won a prize|lucky draw|free gift|"
            r"work from home|part[- ]time job|like (?:videos|youtube)|double your money|"
            r"guaranteed returns|ghar baithe|inaam|lottery lagi)\b",
            0.75,
        ),
        cue(r"घर बैठे|कमाएं|इनाम|लॉटरी|जीत", 0.75),
    ),
    "link_requests_login_or_kyc": (
        cue(r"https?://|www\.|bit\.ly|tinyurl|\b[a-z0-9-]+\.(?:xyz|top|online|site|link)\b", 0.3),
        cue(
            r"\b(?:kyc|update (?:your )?(?:kyc|pan|aadhaar|details)|verify (?:your )?"
            r"(?:account|identity|details)|log ?in|sign in|re-?activate|unblock)\b",
            0.35,
            negatable=True,
        ),
        cue(r"\b(?:click|open|visit|tap)\W+(?:\w+\W+){0,3}?(?:link|here|url)\b", 0.5),
        cue(r"\b(?:link (?:pe|par) click|link kholo|kyc update karo)\b", 0.7),
        cue(r"लिंक|केवाईसी", 0.6),
    ),
    "threatens_consequence": (
        cue(
            r"\b(?:blocked|suspend(?:ed)?|deactivat(?:e|ed)|frozen|freeze|arrest(?:ed)?|"
            r"legal action|fir|warrant|penalty|fine of|disconnect(?:ed)?|terminated|jail)\b",
            0.75,
            negatable=True,
        ),
        cue(r"\b(?:band ho jayega|block ho jayega|giraftar|jail ho|case darj|kat jayega)\b", 0.8),
        cue(r"\b(?:digital arrest|money laundering|drugs (?:found|in))\b", 0.85),
        cue(r"बंद हो जाएगा|ब्लॉक|गिरफ्तार|जेल|कानूनी कार्रवाई|अरेस्ट|ड्रग्स|मनी लॉन्ड्रिंग|वारंट", 0.8),
    ),
}

# How much each indicator says about "this is a scam" (weights for is_fraud_related).
FRAUD_EVIDENCE_WEIGHTS: dict[str, float] = {
    "requests_otp_or_password": 0.9,
    "link_requests_login_or_kyc": 0.7,
    "unrealistic_offer": 0.7,
    "requests_payment_or_fee": 0.5,
    "threatens_consequence": 0.6,
    "moves_off_platform": 0.4,
    "urgency": 0.4,
    "impersonates_authority": 0.3,
}

# Direct scam cues for stages the indicators do not cover.
STAGE_CUES: dict[str, tuple[Cue, ...]] = {
    "S1_INITIAL_CONTACT": (
        cue(
            r"\b(?:hello dear|hi dear|congratulations|you have been selected|"
            r"we found your (?:profile|resume))\b",
            0.6,
        ),
    ),
    "S6_ACCOUNT_TAKEOVER": (
        cue(
            r"\b(?:anydesk|teamviewer|quick ?support|screen shar(?:e|ing)|remote access|"
            r"sim swap|new sim|esim|account (?:was |has been )?(?:hacked|compromised|accessed)|"
            r"new device)\b",
            0.85,
        ),
    ),
    "S8_MONEY_MOVEMENT": (
        cue(
            r"\b(?:mule|commission for (?:using|receiving)|rent (?:your|my) account|"
            r"transfer (?:it )?to (?:these|multiple|other|another) accounts?|"
            r"usdt|crypto(?:currency)? wallet|withdraw (?:it|the money) and)\b",
            0.85,
        ),
    ),
}

# Job vocabulary that places a scam at S1 but is no scam evidence by itself (a genuine interview
# invite says "hiring" too): it shapes the stage choice, never `is_fraud_related`.
STAGE_CONTEXT_CUES: dict[str, tuple[Cue, ...]] = {
    "S1_INITIAL_CONTACT": (cue(r"\b(?:job (?:offer|opportunity)|hr from|hiring)\b", 0.6),),
}

# Indicator -> stage it points to, with the strength of that link.
STAGE_FROM_INDICATOR: dict[str, tuple[str, float]] = {
    "requests_otp_or_password": ("S4_CREDENTIAL_HARVEST", 0.9),
    "requests_payment_or_fee": ("S7_FINANCIAL_EXPLOITATION", 0.85),
    "link_requests_login_or_kyc": ("S3_PHISHING_DELIVERY", 0.9),
    "impersonates_authority": ("S5_IMPERSONATION", 0.6),
    "threatens_consequence": ("S5_IMPERSONATION", 0.3),
    "moves_off_platform": ("S2_SOCIAL_ENGINEERING", 0.6),
    "urgency": ("S2_SOCIAL_ENGINEERING", 0.5),
    "unrealistic_offer": ("S1_INITIAL_CONTACT", 0.6),
}

# How much each indicator adds to manipulation pressure (manipulation_intensity).
PRESSURE_WEIGHTS: dict[str, float] = {
    "threatens_consequence": 0.9,
    "urgency": 0.5,
    "unrealistic_offer": 0.3,
    "impersonates_authority": 0.3,
    "moves_off_platform": 0.2,
}

OTHER_STAGE_WEIGHT = 0.02  # small constant mass for "fraud that fits none of these"
