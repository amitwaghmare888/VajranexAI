"""Scam patterns: KAVACH port, Hinglish and Hindi additions, score, verdict, company."""

from app.tools.scam_patterns import company_mention, scam_score, scan, stages_of, verdict


def ids(text: str) -> list[str]:
    return [m.pattern.id for m in scan(text)]


def test_kavach_english_job_scam_patterns_score_as_scam() -> None:
    text = (
        "Congratulations! You are selected for Data Entry at Globex Infotech Pvt Ltd. "
        "No experience required, interview waived. Salary Rs 45,000 per month. "
        "Pay 1500 registration fee via PhonePe to confirm. Limited seats. WhatsApp me now."
    )

    matches = scan(text)

    assert ids(text) == [
        "upfront_payment",
        "no_experience_or_interview",
        "unrealistic_salary",
        "registration_fee",
        "whatsapp_only",
        "limited_slots",
        "congratulations",
        "interview_waived",
        "upi_payment",
        "selected_for",
    ]
    assert scam_score(matches) == 100
    assert verdict(scam_score(matches)) == "SCAM"
    assert matches[0].phrase == "Pay 1500"
    assert company_mention(text) == ("Globex Infotech Pvt Ltd", 52, 75)


def test_hinglish_and_hindi_patterns() -> None:
    assert ids("Registration ke liye 499 rupaye jaldi bhejo, WhatsApp pe baat karo") == [
        "hinglish_payment",
        "hinglish_off_platform",
        "hinglish_urgency",
    ]
    assert "hinglish_payment" in ids("fees 499 turant bhejo")
    assert "hinglish_urgency" in ids("fees 499 turant bhejo")
    assert "hinglish_easy_money" in ids("ghar baithe daily 3000 kamao")
    assert "hindi_payment" in ids("कृपया शुल्क तुरंत भेजें")
    assert "hindi_urgency" in ids("कृपया शुल्क तुरंत भेजें")


def test_otp_request_needs_an_ask_and_ignores_negation() -> None:
    assert "otp_request" in ids("Please share the OTP you received")
    assert "otp_request" in ids("Bhai OTP bata do")
    assert "otp_request" not in ids("Your OTP is 4821. Do not share it with anyone.")
    assert "otp_request" not in ids("OTP kisi ko mat batao")


def test_english_urgency_and_channel_moves() -> None:
    text = "Pay the fee within 24 hours. Contact HR on WhatsApp +91 91234 56789."

    assert ids(text) == ["english_urgency", "english_off_platform"]


def test_a_fee_request_is_evidence_for_social_engineering_and_financial_exploitation() -> None:
    [match] = scan("A registration fee is required")

    assert stages_of(match.pattern) == ("S7_FINANCIAL_EXPLOITATION", "S2_SOCIAL_ENGINEERING")


def test_benign_text_is_legitimate() -> None:
    assert scan("Kal meeting 11 baje hai, laptop le aana.") == []
    assert verdict(0) == "LEGITIMATE"
    assert verdict(30) == "SUSPICIOUS"
