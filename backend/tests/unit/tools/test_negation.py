"""Negated payment, OTP and credential cues (English, Hinglish, Hindi) in the scam patterns and
the rules decision backend, and scams that deny a fee and then demand one."""

import pytest

from app.decide.backends.rules_backend import indicator_probabilities
from app.decide.service import build_state
from app.tools.negation import is_negated
from app.tools.scam_patterns import scan

REQUESTS = ("requests_payment_or_fee", "requests_otp_or_password")
THRESHOLD = 0.45  # the text agent's lowest band: below it an answer is not even context

NEGATED = {
    "en_no_fee": "There is no fee at any stage of our hiring process.",
    "en_no_registration_fee": "No registration fee is charged for this role.",
    "en_never_ask_money": "We never ask for money or deposits from candidates.",
    "en_never_ask_to_pay": "We will never ask you to pay any fee.",
    "en_free_of_cost": "The training fee is free of cost.",
    "en_waived": "Registration fee waived for all applicants.",
    "en_do_not_share_otp": "Do not share your OTP or password with anyone.",
    "en_bank_never_asks": "HDFC Bank never asks for your OTP.",
    "hinglish_koi_fee_nahi": "Is job ke liye koi fee nahi hai.",
    "hinglish_paise_nahi": "Interview ke liye paise nahi lagenge.",
    "hinglish_otp_mat": "OTP kisi ko mat batao.",
    "hindi_koi_shulk_nahi": "इस नौकरी के लिए कोई शुल्क नहीं है।",
    "hindi_otp_mat": "अपना ओटीपी किसी को मत बताएं।",
}

SCAMS = {
    "en_no_fee_then_pay": "No registration fee. Pay 499 for the training kit today.",
    "en_no_fee_just_pay": "There is no joining fee, just pay Rs 999 security deposit.",
    "en_if_not_paid": "If you do not pay the processing fee today your offer is cancelled.",
    "en_dont_worry_share": "Don't worry, share the OTP to confirm.",
    "hinglish_fee_nahi_phir_bhejo": "Registration fee nahi hai. Bas 500 rupaye bhejo kit ke liye.",
    "hinglish_agar_nahi": "Agar aapne fee nahi bhari to offer cancel ho jayega.",
    "hindi_no_fee_then_pay": "कोई शुल्क नहीं है। बस 500 रुपये जमा करें।",
}


def _requests(text: str) -> dict[str, float]:
    probabilities = indicator_probabilities(build_state(text))
    return {k: p for k in REQUESTS if (p := probabilities[k]) >= THRESHOLD}


def _request_patterns(text: str) -> list[str]:
    return [
        m.pattern.id
        for m in scan(text)
        if m.pattern.indicator in ("payment_request", "credential_request")
    ]


@pytest.mark.parametrize("text", NEGATED.values(), ids=NEGATED.keys())
def test_negated_requests_do_not_fire(text: str) -> None:
    assert _request_patterns(text) == []
    assert _requests(text) == {}


@pytest.mark.parametrize("text", SCAMS.values(), ids=SCAMS.keys())
def test_a_denial_does_not_hide_a_later_or_conditional_demand(text: str) -> None:
    assert _requests(text)


def test_patterns_skip_the_denied_match_and_keep_the_demand() -> None:
    [match] = [m for m in scan(SCAMS["en_no_fee_then_pay"]) if m.pattern.id == "upfront_payment"]
    assert match.phrase == "Pay 499"
    assert "registration_fee" not in _request_patterns(SCAMS["en_no_fee_then_pay"])
    assert "otp_request" in _request_patterns(SCAMS["en_dont_worry_share"])


def test_window_is_clause_bound_and_ignores_the_no_abbreviation() -> None:
    text = "Account no. 12345, pay the fee now"
    assert not is_negated(text, text.index("pay"), text.index("pay") + 3)
    denial = "no fee"
    assert is_negated(denial, 3, 6)
