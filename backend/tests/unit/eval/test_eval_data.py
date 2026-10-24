"""The evaluation datasets meet the Sprint 5 spec, and the committed split and threat-intelligence
listing are exactly what their generators produce (nothing edited by hand)."""

from collections import Counter

from eval.dataset import load_messages, load_sequences, load_split, messages_in
from eval.make_split import stratified_split
from eval.sequences import prefixes
from eval.ti import load_listing, make_listing

SCAM_TYPES = {
    "job_task",
    "kyc_phishing",
    "digital_arrest",
    "customs_parcel",
    "lottery",
    "crypto_investment",
    "loan_app",
    "electricity_bill",
    "refund_screen_share",
}
GENUINE_TYPES = {
    "bank_alert",
    "otp",
    "interview_invite",
    "delivery_update",
    "family_chat",
    "work_chat",
}


def test_messages_cover_every_type_and_language() -> None:
    items = load_messages()
    labels = Counter(m.label for m in items)

    assert labels["scam"] >= 60
    assert labels["genuine"] >= 30
    assert {m.scam_type for m in items if m.label == "scam"} == SCAM_TYPES
    assert {m.genuine_type for m in items if m.label == "genuine"} == GENUINE_TYPES
    for label in ("scam", "genuine"):
        assert {m.language for m in items if m.label == label} == {"en", "hinglish", "hi"}


def test_split_file_is_the_generated_stratified_split() -> None:
    items = load_messages()
    assignment = load_split()

    assert assignment == stratified_split(items)
    for stratum in {(m.label, m.language) for m in items}:
        members = [m for m in items if (m.label, m.language) == stratum]
        dev = sum(assignment[m.id] == "dev" for m in members)
        assert abs(dev - 0.4 * len(members)) <= 0.5
    assert len(messages_in("dev")) + len(messages_in("test")) == len(items)


def test_sequences_have_scored_prefixes() -> None:
    sequences = load_sequences()

    assert len(sequences) >= 15
    assert all(prefixes(s) for s in sequences)
    assert sum(bool(p.next_stages) for s in sequences for p in prefixes(s)) >= 30


def test_threat_intel_listing_is_the_generated_one() -> None:
    assert load_listing() == make_listing()
