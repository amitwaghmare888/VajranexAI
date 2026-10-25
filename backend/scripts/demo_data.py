"""The demo workspace's cases and watchlist (`just demo`). Every message is synthetic.

Texts are reused from the golden cases (`tests/golden/`) and the evaluation set
(`eval/data/messages.json`, `eval/data/sequences.json`); only the TechNova security deposit
message is new. Phone numbers, UPI IDs, domains and people are invented.

Each case is created `days_ago` before the seed runs; cases and watchlist entries are applied
in that order, so a watchlist entry only matches the cases created after it.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

BACKEND_ROOT = Path(__file__).resolve().parents[1]
GOLDEN = BACKEND_ROOT / "tests" / "golden"
EVAL_DATA = BACKEND_ROOT / "eval" / "data"

Risk = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
TECHNOVA_PHONE = "+91 98765 43210"
TECHNOVA_UPI = "hr.technova@okaxis"


@dataclass(frozen=True, slots=True)
class DemoEvidence:
    kind: Literal["text", "chat"]
    source_name: str
    text: str


@dataclass(frozen=True, slots=True)
class DemoCase:
    key: str
    title: str
    description: str
    days_ago: float
    evidence: tuple[DemoEvidence, ...]
    expected_risk: Risk
    genuine: bool = False


@dataclass(frozen=True, slots=True)
class DemoWatch:
    type: str
    value: str
    status: Literal["malicious", "suspicious"]
    note: str
    days_ago: float


def _golden(name: str) -> str:
    return (GOLDEN / name).read_text(encoding="utf-8").strip()


def _message(message_id: str) -> str:
    messages = json.loads((EVAL_DATA / "messages.json").read_text(encoding="utf-8"))
    return str(next(m["text"] for m in messages if m["id"] == message_id)).strip()


def _sequence(sequence_id: str) -> dict[str, Any]:
    sequences = json.loads((EVAL_DATA / "sequences.json").read_text(encoding="utf-8"))
    return dict(next(s for s in sequences if s["id"] == sequence_id))


def chat_export(sequence_id: str, start: datetime) -> str:
    """An evaluation sequence written as a WhatsApp export, one message every seven minutes
    from `start` (local time, as WhatsApp writes it)."""
    sequence = _sequence(sequence_id)
    lines = []
    for index, message in enumerate(sequence["messages"]):
        sent = start + timedelta(minutes=7 * index)
        name = sequence["scammer"] if message["from"] == "scammer" else sequence["victim"]
        lines.append(f"{sent:%d/%m/%Y, %H:%M} - {name}: {message['text']}")
    return "\n".join(lines)


SECURITY_DEPOSIT = (
    "TechNova Solutions Pvt Ltd HR desk: aapka laptop aur joining kit dispatch ke liye "
    "refundable security deposit Rs 4,999 aaj 6 baje tak bhejo UPI hr.technova@okaxis pe. "
    "Deposit ke bina joining cancel ho jayegi. Confirm karne ke liye WhatsApp karo "
    "+91 98765 43210."
)


def demo_cases(now: datetime) -> list[DemoCase]:
    """The demo cases, oldest first. `now` dates the chat exports built from sequences."""

    def chat(sequence_id: str, days_ago: float) -> DemoEvidence:
        # The victim's chat ends about a day before the case is opened.
        start = (now - timedelta(days=days_ago + 1)).replace(hour=10, minute=4)
        return DemoEvidence("chat", "WhatsApp chat export", chat_export(sequence_id, start))

    def text(body: str, source: str = "Pasted text") -> DemoEvidence:
        return DemoEvidence("text", source, body)

    cases = [
        DemoCase(
            "technova_offer",
            "TechNova data entry offer (Hinglish)",
            "Victim was offered a work-from-home data entry job on WhatsApp.",
            20.2,
            (text(_golden("fake_job_hinglish/message.txt"), "WhatsApp message"),),
            "CRITICAL",
        ),
        DemoCase(
            "sbi_kyc",
            "SBI YONO KYC SMS with lookalike link",
            "SMS asking to update KYC on a lookalike SBI domain.",
            18.4,
            (text(_golden("phishing_link_case/message.txt"), "SMS"),),
            "CRITICAL",
        ),
        DemoCase(
            "cbi_arrest",
            "CBI digital arrest call (Hindi)",
            "Caller posing as police kept the victim on a video call and demanded money.",
            16.1,
            (text(_message("s-arr-01"), "Call transcript"),),
            "HIGH",
        ),
        DemoCase(
            "technova_fee",
            "TechNova joining fee",
            "Second victim of the TechNova offer paid a registration fee.",
            13.6,
            (DemoEvidence("chat", "WhatsApp chat export", _golden("whatsapp_job_scam/chat.txt")),),
            "CRITICAL",
        ),
        DemoCase(
            "youtube_task",
            "YouTube likes task scam (Telegram)",
            "Paid per YouTube like, then asked for a prepaid task.",
            11.3,
            (text(_message("s-job-04"), "Telegram message"),),
            "MEDIUM",
        ),
        DemoCase(
            "crypto",
            "Crypto trading returns",
            "Guaranteed daily profit, then a tax before withdrawal.",
            9.2,
            (chat("q-05", 9.2),),
            "HIGH",
        ),
        DemoCase(
            "infoplus_interview",
            "Infoplus interview invite",
            "Interview invitation the candidate wanted checked.",
            7.5,
            (text(_golden("benign_trial_pack/interview_invite.txt"), "Email"),),
            "LOW",
            genuine=True,
        ),
        DemoCase(
            "instant_loan",
            "Instant loan processing fee",
            "Loan app asked for a processing fee, then threatened the borrower.",
            6.3,
            (chat("q-16", 6.3),),
            "HIGH",
        ),
        DemoCase(
            "electricity",
            "Electricity disconnection SMS",
            "SMS threatening disconnection tonight unless a small amount is paid.",
            4.4,
            (text(_message("s-ele-04"), "SMS"),),
            "HIGH",
        ),
        DemoCase(
            "technova_deposit",
            "TechNova security deposit",
            "Third TechNova victim asked for a refundable security deposit.",
            2.6,
            (text(SECURITY_DEPOSIT, "WhatsApp message"),),
            "HIGH",
        ),
        DemoCase(
            "hdfc_debit",
            "HDFC debit alert",
            "Debit alert the account holder wanted checked.",
            0.8,
            (text(_golden("benign_trial_pack/bank_alert.txt"), "SMS"),),
            "LOW",
            genuine=True,
        ),
    ]
    return sorted(cases, key=lambda c: -c.days_ago)


# Quick Check in the demo: a Hindi electricity bill SMS asking for money on a UPI ID.
QUICK_CHECK_ID = "s-ele-05"
QUICK_CHECK_RISKS = ("HIGH", "CRITICAL")


def quick_check_text() -> str:
    return _message(QUICK_CHECK_ID)


WATCHLIST: list[DemoWatch] = [
    DemoWatch(
        "Account",
        "verify.cbi@ybl",
        "suspicious",
        "Reported by a bank as a mule account used in fake police calls.",
        17.0,
    ),
    DemoWatch(
        "Domain",
        "sbi-kyc-update.in",
        "malicious",
        "Lookalike SBI domain from the YONO KYC SMS. Any new case with it is flagged.",
        15.0,
    ),
    DemoWatch(
        "Phone",
        TECHNOVA_PHONE,
        "malicious",
        "TechNova fake HR number: two job-offer victims so far, asks for joining fees.",
        10.0,
    ),
    DemoWatch(
        "Domain",
        "jaldi-cash.top",
        "malicious",
        "Instant loan app download site; borrowers report harassment.",
        8.0,
    ),
]
