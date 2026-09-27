"""Corroboration engine: exact confidences and statuses to two decimals."""

import pytest

from app.core.schemas import Severity, Signal, SignalFamily
from app.corroboration.engine import (
    ClaimDraft,
    OrganizationFact,
    ReuseFact,
    claims_from_organizations,
    claims_from_reuse,
    claims_from_signals,
    combine,
    severity_for,
    status_for,
)


def sig(name: str, family: SignalFamily, confidence: float, severity: Severity = "HIGH") -> Signal:
    return Signal(
        name=name,
        family=family,
        severity=severity,
        confidence=confidence,
        detail="",
        artifact_id=f"a-{name}-{family}-{confidence}",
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


def test_weak_evidence_is_context() -> None:
    assert status_for(1, 0.45) == "CONTEXT"
    assert status_for(2, 0.79) == "INFERRED"
    assert status_for(2, 0.8) == "CONFIRMED"
    assert severity_for(["LOW", "CRITICAL"], "CONFIRMED") == "CRITICAL"


def test_identifier_reuse_claims() -> None:
    [one, three] = claims_from_reuse(
        [ReuseFact("Phone", "+91 98765 43210", 1, "a1"), ReuseFact("Account", "x@okaxis", 3, "a2")]
    )

    assert one.statement == "Phone +91 98765 43210 also appears in 1 other case(s)"
    assert (one.confidence, one.status) == (0.6, "INFERRED")
    assert (three.confidence, three.status) == (0.8, "INFERRED")
    assert three.supports[0].family == "kg_cross_case"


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


def test_a_claim_without_support_is_rejected() -> None:
    with pytest.raises(ValueError, match="no supporting artifact"):
        ClaimDraft("x", "x", "INFERRED", "LOW", 0.5, None, (), ())
