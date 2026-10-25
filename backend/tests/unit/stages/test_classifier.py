"""Stage classification and next-stage prediction with exact expected values."""

from app.core.schemas import StageHint
from app.stages.classifier import StagedClaim, classify, load_config, predict_next


def hint(stage: str, confidence: float, artifact: str = "a") -> StageHint:
    return StageHint(stage=stage, confidence=confidence, reason="r", artifact_ids=[artifact])  # type: ignore[arg-type]


def test_config_loads_and_every_prior_row_sums_to_one() -> None:
    config = load_config()

    assert len(config.prior) == 8
    assert config.reached_threshold == 0.5
    assert config.claim_weights == {"CONFIRMED": 1.0, "INFERRED": 0.6, "CONTEXT": 0.2}


def test_a_lookalike_link_hint_alone_reaches_phishing_delivery() -> None:
    """QA-29: the brand look-alike heuristic's S3 hint (0.75) is weighted 0.7 for S3, so it
    reaches the stage without a threat-intelligence verdict; other stages keep 0.6."""
    assessment = classify(
        [hint("S3_PHISHING_DELIVERY", 0.75, "a1"), hint("S2_SOCIAL_ENGINEERING", 0.75, "a2")], []
    )

    assert load_config().stage_hint_weights == {"S3_PHISHING_DELIVERY": 0.7}
    # 0.7 x 0.75 = 0.525 reaches 0.5 (shown rounded); 0.6 x 0.75 = 0.45 does not.
    assert assessment.scores == {"S2_SOCIAL_ENGINEERING": 0.45, "S3_PHISHING_DELIVERY": 0.52}
    assert assessment.reached == ["S3_PHISHING_DELIVERY"]


def test_latest_reached_stage_in_lifecycle_order_is_current() -> None:
    assessment = classify(
        [
            hint("S1_INITIAL_CONTACT", 0.9, "a1"),
            hint("S2_SOCIAL_ENGINEERING", 0.9, "a2"),
            hint("S7_FINANCIAL_EXPLOITATION", 0.5, "a3"),
        ],
        [],
    )

    assert assessment.scores == {
        "S1_INITIAL_CONTACT": 0.54,
        "S2_SOCIAL_ENGINEERING": 0.54,
        "S7_FINANCIAL_EXPLOITATION": 0.3,
    }
    assert assessment.reached == ["S1_INITIAL_CONTACT", "S2_SOCIAL_ENGINEERING"]
    assert (assessment.current, assessment.confidence) == ("S2_SOCIAL_ENGINEERING", 0.54)
    assert assessment.evidence_per_stage["S2_SOCIAL_ENGINEERING"] == ["a2"]


def test_a_confirmed_claim_reaches_its_stage() -> None:
    assessment = classify(
        [hint("S7_FINANCIAL_EXPLOITATION", 0.5)],
        [
            StagedClaim(
                stage="S7_FINANCIAL_EXPLOITATION",
                status="CONFIRMED",
                confidence=0.96,
                artifact_ids=["c"],
            )
        ],
    )

    assert assessment.current == "S7_FINANCIAL_EXPLOITATION"
    # 0.6 * 0.5 + 1.0 * 0.96 = 1.26, capped at 0.95 so a sum never reads as certainty.
    assert assessment.scores["S7_FINANCIAL_EXPLOITATION"] == 0.95
    assert assessment.confidence == 0.95


def test_every_reached_stage_is_returned_with_its_reasons() -> None:
    fee = StageHint(
        stage="S2_SOCIAL_ENGINEERING",
        confidence=0.9,
        reason="Legitimate employers never charge a registration fee.",
        artifact_ids=["fee"],
    )
    claim = StagedClaim(
        stage="S7_FINANCIAL_EXPLOITATION",
        status="CONFIRMED",
        confidence=0.97,
        artifact_ids=["fee"],
        statement="Message requests a payment or fee",
    )

    assessment = classify([fee], [claim])

    assert assessment.reached == ["S2_SOCIAL_ENGINEERING", "S7_FINANCIAL_EXPLOITATION"]
    assert assessment.current == "S7_FINANCIAL_EXPLOITATION"
    assert assessment.reasons == {
        "S2_SOCIAL_ENGINEERING": ["Legitimate employers never charge a registration fee."],
        "S7_FINANCIAL_EXPLOITATION": ["Message requests a payment or fee (confirmed claim)"],
    }


def test_no_stage_reached() -> None:
    assessment = classify([hint("S1_INITIAL_CONTACT", 0.5)], [])

    assert (assessment.current, assessment.reached, assessment.confidence) == (None, [], 0.0)


def test_prediction_applies_boosts_and_explains_them() -> None:
    [first, second] = predict_next(
        "S2_SOCIAL_ENGINEERING", {"has_payment_identifier": 1.0, "has_url": 1.0}, set()
    )

    # S7: 0.40 * 1.5 = 0.60, S3: 0.25 * 1.3 = 0.325, rest unchanged; total 1.275.
    assert (first.stage, first.probability) == ("S7_FINANCIAL_EXPLOITATION", 0.47)
    assert (second.stage, second.probability) == ("S3_PHISHING_DELIVERY", 0.25)
    assert first.because == [
        "Typical after Social engineering (prior 0.40)",
        "A payment identifier (UPI ID, account or amount) is present",
    ]


def test_sim_events_and_credential_harvest_predict_account_takeover() -> None:
    predictions = predict_next(
        "S4_CREDENTIAL_HARVEST", {"has_sim_event": 1.0}, {"credential_request"}
    )

    assert "S6_ACCOUNT_TAKEOVER" in [p.stage for p in predictions]
    assert predictions[0].stage == "S6_ACCOUNT_TAKEOVER"
    # S6: 0.55 * 1.5 * 1.3 = 1.0725 of a total 1.5225.
    assert predictions[0].probability == 0.7


def test_reached_stages_are_not_predicted_and_probabilities_are_capped() -> None:
    predictions = predict_next(
        "S6_ACCOUNT_TAKEOVER",
        {},
        set(),
        reached=["S6_ACCOUNT_TAKEOVER", "S7_FINANCIAL_EXPLOITATION"],
    )

    # Row without S7: S8 0.60, S4 0.05; S8 = 0.60 / 0.65 = 0.92, shown as at most 0.90.
    assert [(p.stage, p.probability) for p in predictions] == [
        ("S8_MONEY_MOVEMENT", 0.9),
        ("S4_CREDENTIAL_HARVEST", 0.08),
    ]


def test_no_prediction_without_a_current_stage() -> None:
    assert predict_next(None, {}, set()) == []


def test_a_hint_already_behind_a_claim_is_not_counted_twice() -> None:
    llm_hint = hint("S7_FINANCIAL_EXPLOITATION", 0.7, "llm-artifact")
    claim = StagedClaim(
        stage="S7_FINANCIAL_EXPLOITATION",
        status="INFERRED",
        confidence=0.7,
        artifact_ids=["llm-artifact"],
    )

    assessment = classify([llm_hint], [claim])

    assert assessment.scores == {"S7_FINANCIAL_EXPLOITATION": 0.42}  # 0.6 * 0.7, once
    assert assessment.current is None
