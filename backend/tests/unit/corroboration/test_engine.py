"""Corroboration engine: exact confidences and statuses to two decimals."""

import pytest

from app.agents.text_agent import SIGNAL_THRESHOLD
from app.core.schemas import Severity, Signal, SignalFamily
from app.corroboration.engine import (
    BrandMention,
    ClaimDraft,
    LookalikeFact,
    OrganizationFact,
    ReuseFact,
    claims_from_lookalikes,
    claims_from_organizations,
    claims_from_reuse,
    claims_from_signals,
    combine,
    severity_for,
    status_for,
)
from app.corroboration.templates import SIGNAL_STRENGTH


def sig(
    name: str,
    family: SignalFamily,
    confidence: float,
    severity: Severity = "HIGH",
    subject: str | None = None,
) -> Signal:
    return Signal(
        name=name,
        family=family,
        severity=severity,
        confidence=confidence,
        detail="",
        artifact_id=f"a-{name}-{family}-{confidence}-{subject}",
        subject=subject,
    )


def by_template(claims: list[ClaimDraft]) -> dict[str, ClaimDraft]:
    return {claim.template_id: claim for claim in claims}


def test_noisy_or_over_family_maxima_capped_at_097() -> None:
    assert combine([0.9]) == 0.9
    assert combine([0.6, 0.5]) == 0.8
    assert combine([0.9, 0.8]) == 0.97  # 0.98 capped
    assert combine([]) == 0.0


def test_two_families_confirm_and_raise_severity() -> None:
    claims = by_template(
        claims_from_signals(
            [
                sig("pattern:registration_fee", "lexical", 0.9),
                sig("pattern:upi_payment", "lexical", 0.8),  # same family: max only
                sig("llm:payment_request", "llm", 0.6, "LOW"),
            ]
        )
    )

    payment = claims["payment_request"]
    assert payment.confidence == 0.96  # 1 - (1 - 0.9)(1 - 0.6)
    assert payment.status == "CONFIRMED"
    assert payment.severity == "CRITICAL"  # HIGH raised one level
    assert payment.stage == "S7_FINANCIAL_EXPLOITATION"
    assert payment.mitre_ids == ("T1657",)
    assert len(payment.supports) == 3


def test_pattern_rules_and_the_rules_decision_backend_do_not_corroborate() -> None:
    # Both are keyword methods ("lexical"): the rules decision answer adds no independence.
    claims = by_template(
        claims_from_signals(
            [
                sig("pattern:registration_fee", "lexical", 0.9),
                sig("decide:requests_payment_or_fee", "lexical", 0.95),
            ]
        )
    )

    payment = claims["payment_request"]
    assert (payment.confidence, payment.status, payment.severity) == (0.95, "INFERRED", "HIGH")


def test_one_family_is_inferred_and_the_decision_layer_never_confirms_alone() -> None:
    claims = by_template(
        claims_from_signals([sig("decide:requests_otp_or_password", "laya", 0.93, "CRITICAL")])
    )

    credential = claims["credential_request"]
    assert (credential.confidence, credential.status, credential.severity) == (
        0.93,
        "INFERRED",
        "CRITICAL",
    )
    assert "coordinated_scam_indicators" not in claims


def test_coordinated_scam_indicators_count_three_families() -> None:
    claims = by_template(
        claims_from_signals(
            [
                sig("pattern:congratulations", "lexical", 0.6, "MEDIUM"),
                sig("decide:is_fraud_related", "laya", 0.7),
                sig("llm:unrealistic_offer", "llm", 0.7, "MEDIUM"),
            ]
        )
    )

    claim = claims["coordinated_scam_indicators"]
    assert claim.confidence == 0.96  # 1 - 0.4 * 0.3 * 0.3 = 0.964
    assert claim.status == "CONFIRMED"
    assert claim.mitre_ids == ("T1566",)


def test_strong_decision_indicators_feed_the_coordinated_claim() -> None:
    # EVAL-1: a threat at signal strength is a scam indicator even with no pattern match.
    claims = by_template(
        claims_from_signals([sig("decide:threatens_consequence", "lexical", 0.76, "MEDIUM")])
    )

    claim = claims["coordinated_scam_indicators"]
    assert (claim.confidence, claim.status, claim.severity) == (0.76, "INFERRED", "MEDIUM")


@pytest.mark.parametrize(
    "signal",
    [
        sig("decide:threatens_consequence", "lexical", 0.74, "LOW"),  # below signal strength
        sig("decide:moves_off_platform", "lexical", 0.56, "LOW"),
        sig("decide:impersonates_authority", "laya", 0.83, "MEDIUM"),  # genuine banks show it
        sig("decide:urgency", "lexical", 0.81, "LOW"),  # "if not done by you, call now"
    ],
)
def test_weak_and_sender_indicators_make_no_coordinated_claim(signal: Signal) -> None:
    assert "coordinated_scam_indicators" not in by_template(claims_from_signals([signal]))


def test_signal_strength_matches_the_decision_layer_band() -> None:
    assert SIGNAL_STRENGTH == SIGNAL_THRESHOLD


def test_weak_evidence_is_context() -> None:
    assert status_for(1, 0.45) == "CONTEXT"
    assert status_for(2, 0.79) == "INFERRED"
    assert status_for(2, 0.8) == "CONFIRMED"
    assert severity_for(["LOW", "CRITICAL"], "CONFIRMED") == "CRITICAL"


def test_identifier_reuse_claims() -> None:
    [one, three] = claims_from_reuse(
        [ReuseFact("Phone", "+91 98765 43210", 1, "a1"), ReuseFact("Account", "x@okaxis", 3, "a2")]
    )

    assert one.statement == "Phone +91 98765 43210 also appears in 1 other case"
    assert (one.confidence, one.status) == (0.6, "INFERRED")
    assert (three.confidence, three.status) == (0.8, "INFERRED")
    assert three.supports[0].family == "kg_cross_case"
    assert three.statement == "Account x@okaxis also appears in 3 other cases"


def test_reuse_claims_defang_links_like_every_other_claim() -> None:
    """QA-28: the URL claim said hxxp://...[.]in but the domain reuse claim was raw."""
    [domain] = claims_from_reuse([ReuseFact("Domain", "technova-careers.in", 2, "a1")])

    assert domain.statement == "Domain technova-careers[.]in also appears in 2 other cases"


def test_organisation_claims_are_context_and_merged_by_name() -> None:
    [claim] = claims_from_organizations(
        [
            OrganizationFact("TechNova Solutions", "a1", "lexical"),
            OrganizationFact("technova solutions", "a2", "llm"),
        ]
    )

    assert claim.status == "CONTEXT"
    assert claim.statement == "Message names the organisation TechNova Solutions"
    assert [s.artifact_id for s in claim.supports] == ["a1", "a2"]


def test_organisation_names_differing_in_punctuation_and_spacing_make_one_claim() -> None:
    [claim] = claims_from_organizations(
        [
            OrganizationFact("technova solutions pvt ltd", "a1", "lexical"),
            OrganizationFact("  TechNova  Solutions Pvt Ltd. ", "a2", "llm"),
            OrganizationFact("TechNova Solutions Pvt Ltd", "a3", "lexical"),
        ]
    )

    assert claim.statement == "Message names the organisation TechNova Solutions Pvt Ltd"
    assert [s.artifact_id for s in claim.supports] == ["a1", "a2", "a3"]
    assert {s.family for s in claim.supports} == {"lexical", "llm"}


def test_a_claim_without_support_is_rejected() -> None:
    with pytest.raises(ValueError, match="no supporting artifact"):
        ClaimDraft("x", "x", "INFERRED", "LOW", 0.5, None, (), ())


LINK = "http://sbi-kyc-update.in/login"
OTHER_LINK = "https://bit.ly/3xYz"


def test_a_link_confirmed_by_a_source_and_the_heuristics() -> None:
    [claim] = claims_from_signals(
        [
            sig("ti_url:urlhaus", "urlhaus", 0.6, "MEDIUM", LINK),
            sig("url:shortener", "url_heuristic", 0.5, "MEDIUM", LINK),
            sig("url:login_keywords", "url_heuristic", 0.4, "MEDIUM", LINK),  # same family
            sig("ti_ip:abuseipdb", "abuseipdb", 1.0, "HIGH", LINK),  # not a link verdict
        ]
    )

    assert claim.template_id == "malicious_link"
    assert claim.statement == (
        "Link is a known malicious or phishing URL: hxxp://sbi-kyc-update[.]in/login"
    )
    assert (claim.status, claim.confidence, claim.severity) == ("CONFIRMED", 0.8, "HIGH")
    assert (claim.stage, claim.mitre_ids) == ("S3_PHISHING_DELIVERY", ("T1566",))
    assert {s.family for s in claim.supports} == {"urlhaus", "url_heuristic"}


def test_sources_corroborate_by_family_and_cap_at_097() -> None:
    [claim] = claims_from_signals(
        [
            sig("ti_url:virustotal", "virustotal", 0.9, "HIGH", LINK),
            sig("ti_url:virustotal", "virustotal", 0.75, "HIGH", LINK),  # domain verdict
            sig("ti_url:safe_browsing", "safe_browsing", 0.95, "HIGH", LINK),
        ]
    )

    assert (claim.status, claim.confidence, claim.severity) == ("CONFIRMED", 0.97, "CRITICAL")
    assert len(claim.supports) == 3


def test_signals_about_different_links_never_corroborate() -> None:
    claims = claims_from_signals(
        [
            sig("ti_url:virustotal", "virustotal", 0.9, "HIGH", LINK),
            sig("url:shortener", "url_heuristic", 0.5, "MEDIUM", OTHER_LINK),
        ]
    )

    [claim] = claims  # the shortener alone is no "known malicious" link
    assert (claim.status, claim.confidence) == ("INFERRED", 0.9)
    assert "sbi-kyc-update" in claim.statement


def test_heuristics_alone_make_no_malicious_link_claim() -> None:
    assert (
        claims_from_signals([sig("url:brand_lookalike", "url_heuristic", 0.75, "HIGH", LINK)]) == []
    )


def _lookalike(artifact_id: str = "a-lookalike") -> LookalikeFact:
    return LookalikeFact("sbi-kyc-update.in", "sbi", "SBI", artifact_id, 0.75, "HIGH")


def test_a_lookalike_domain_and_the_text_naming_the_brand_confirm_impersonation() -> None:
    [claim] = claims_from_lookalikes(
        [_lookalike(), _lookalike("a-second-url")], [BrandMention("sbi", "a-mention", "lexical")]
    )

    assert claim.statement == (
        "Lookalike domain impersonates a brand: sbi-kyc-update[.]in imitates SBI"
    )
    assert (claim.status, claim.confidence, claim.severity) == ("CONFIRMED", 0.88, "CRITICAL")
    assert (claim.stage, claim.mitre_ids) == ("S5_IMPERSONATION", ("T1583.001", "T1656"))
    assert [(s.artifact_id, s.family) for s in claim.supports] == [
        ("a-lookalike", "url_heuristic"),
        ("a-second-url", "url_heuristic"),
        ("a-mention", "lexical"),
    ]


def test_each_family_naming_the_brand_counts_once() -> None:
    mentions = [
        BrandMention("sbi", "a-1", "lexical"),
        BrandMention("sbi", "a-2", "lexical"),
        BrandMention("sbi", "a-3", "llm"),
    ]

    [claim] = claims_from_lookalikes([_lookalike()], mentions)

    assert claim.confidence == 0.94  # 1 - (1 - 0.75)(1 - 0.5)(1 - 0.5)


def test_no_impersonation_claim_without_the_brand_named() -> None:
    assert claims_from_lookalikes([_lookalike()], [BrandMention("hdfc", "a", "lexical")]) == []
