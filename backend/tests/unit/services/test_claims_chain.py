"""Corroboration chain helpers: the evidence excerpt around a span, and verdict labels."""

from app.services.claims_service import EXCERPT_CONTEXT_CHARS, Excerpt, excerpt, verdict_label


def test_the_excerpt_marks_the_span_inside_the_evidence_text() -> None:
    text = "x" * 200 + " Registration fee turant bhejo " + "y" * 200

    found = excerpt(text, "registration FEE")  # spans are matched without case

    assert found is not None
    assert found.text[found.highlight_start : found.highlight_end] == "Registration fee"
    assert found.text.startswith("…")
    assert found.text.endswith("…")
    assert len(found.text) == 2 + 2 * EXCERPT_CONTEXT_CHARS + len("Registration fee")


def test_a_short_text_has_no_ellipsis_and_a_missing_span_stands_alone() -> None:
    assert excerpt("Pay now", "Pay") == Excerpt("Pay now", 0, 3)
    assert excerpt(None, "CreationDate: D:2026") == Excerpt("CreationDate: D:2026", 0, 20)
    assert excerpt("text", None) is None


def test_verdict_labels() -> None:
    assert verdict_label("ti_verdict", {"verdict": "malicious", "score": 0.9}) == "Malicious · 0.90"
    assert verdict_label("pattern_match", {"reason": "Asks for a fee"}) == "Asks for a fee"
    assert verdict_label("telecom_event", {"event": "OTP_REQUEST"}) == "Simulated otp request"
    assert (
        verdict_label("shared_entity", {"other_case_ids": ["a", "b"]}) == "Seen in 2 other case(s)"
    )
    assert verdict_label("brand_mention", {"name": "SBI"}) == "Names SBI"
