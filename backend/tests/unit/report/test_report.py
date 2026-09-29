"""Report builder rules and the narrative fact check."""

from datetime import UTC, datetime
from typing import Any

from app.core.schemas import (
    ReportClaim,
    ReportIdentifier,
    ReportSupport,
    StageAssessment,
    StagePrediction,
)
from app.infra.llm_prompt import MAX_INPUT_CHARS
from app.report.builder import ReportInputs, build_report, recommended_actions, risk_level
from app.report.narrative import fact_check, report_facts, write_narrative
from tests.helpers import fake_llm

NOW = datetime(2026, 9, 27, tzinfo=UTC)


def claim(statement: str, status: str, severity: str, confidence: float) -> ReportClaim:
    return ReportClaim(
        id=statement,
        statement=statement,
        status=status,  # type: ignore[arg-type]
        severity=severity,  # type: ignore[arg-type]
        confidence=confidence,
        stage=None,
        mitre_ids=[],
        support=[
            ReportSupport(artifact_id="a", tool="scam_patterns", family="lexical", excerpt="fee")
        ],
    )


def inputs(**overrides: Any) -> ReportInputs:
    values: dict[str, Any] = {
        "case_id": "c",
        "run_id": "r",
        "claims": [
            claim("Message requests a payment or fee", "CONFIRMED", "CRITICAL", 0.96),
            claim("Message names the organisation Globex", "CONTEXT", "LOW", 0.5),
        ],
        "stage": StageAssessment(
            current="S2_SOCIAL_ENGINEERING",
            confidence=0.93,
            reached=["S1_INITIAL_CONTACT", "S2_SOCIAL_ENGINEERING"],
            scores={},
            evidence_per_stage={"S2_SOCIAL_ENGINEERING": ["a2"]},
        ),
        "predictions": [
            StagePrediction(stage="S7_FINANCIAL_EXPLOITATION", probability=0.47, because=["x"])
        ],
        "identifiers": [ReportIdentifier(type="Phone", value="+919876543210", label="98765 43210")],
        "entity_counts": {"Phone": 1},
        "limitations": ["LLM extraction was off."],
        "evidence_count": 1,
        "claim_templates": frozenset({"payment_request"}),
    }
    values.update(overrides)
    return ReportInputs(**values)


def test_risk_comes_from_non_context_claim_severities() -> None:
    assert risk_level(inputs().claims) == "CRITICAL"
    assert risk_level([claim("x", "CONTEXT", "HIGH", 0.9)]) == "LOW"
    assert risk_level([]) == "LOW"


def test_actions_follow_current_stage_next_stage_claims_then_defaults() -> None:
    actions = recommended_actions(
        "S2_SOCIAL_ENGINEERING",
        [StagePrediction(stage="S7_FINANCIAL_EXPLOITATION", probability=0.5, because=[])],
        frozenset({"payment_request"}),
    )

    assert actions[0].startswith("Advise the person to stay on official channels")
    assert actions[1].startswith("Do not pay any fee or deposit")
    assert actions[2].startswith("Record the UPI IDs")
    assert actions[-1].startswith("Do not reply, pay")
    assert len(actions) == len(set(actions))


def test_low_risk_without_payment_identifiers_advises_no_freeze_or_report() -> None:
    quiet = inputs(
        claims=[claim("Message names the organisation Naukri", "CONTEXT", "LOW", 0.5)],
        stage=StageAssessment(
            current=None, confidence=0.0, reached=[], scores={}, evidence_per_stage={}
        ),
        predictions=[],
        claim_templates=frozenset({"organization_named"}),
    )

    report = build_report(quiet, NOW)

    assert report.risk_level == "LOW"
    assert report.recommended_actions[0] == "No fraud indicators in this case need action."
    assert "official website or helpline" in report.recommended_actions[1]
    text = " ".join([*report.recommended_actions, report.narrative]).lower()
    for advice in ("freeze", "1930", "cybercrime.gov.in", "report the"):
        assert advice not in text
    assert "No fraud indicators in this case need action." in report.narrative


def test_low_risk_with_a_payment_identifier_keeps_the_full_advice() -> None:
    upi = ReportIdentifier(type="Account", value="x@okaxis", label="x@okaxis")
    low = inputs(claims=[], identifiers=[upi])

    report = build_report(low, NOW)

    assert report.risk_level == "LOW"
    assert report.recommended_actions[-1].startswith("Do not reply, pay")


def test_report_fields_limitations_and_template_narrative() -> None:
    report = build_report(inputs(), NOW)

    assert report.risk_level == "CRITICAL"
    assert report.risk_rationale == [
        "Confirmed: Message requests a payment or fee (confidence 0.96)"
    ]
    assert report.current_stage is not None
    assert report.current_stage.name == "Social engineering"
    assert report.predicted_next[0].name == "Financial exploitation"
    assert report.reached_stages == ["S1_INITIAL_CONTACT", "S2_SOCIAL_ENGINEERING"]
    assert "The assessment rests on a single evidence item." in report.limitations
    assert report.limitations[0] == "LLM extraction was off."
    assert report.narrative_source == "template"
    assert "Overall risk is critical." in report.narrative
    assert "an assessment, not a certainty" in report.narrative


def test_fact_check_rejects_unknown_identifiers_and_long_text() -> None:
    report = build_report(inputs(), NOW)

    assert fact_check("Call +91 98765 43210 was used.", report)
    assert not fact_check("Pay to +91 91234 56789 now.", report)
    assert not fact_check("word " * 250, report)


def test_fact_check_accepts_a_bare_domain_the_report_names_as_a_domain_or_url_host() -> None:
    identifiers = [
        ReportIdentifier(type="Domain", value="technova-careers.in", label="technova-careers[.]in"),
        ReportIdentifier(
            type="URL",
            value="https://bitprofit-india.xyz/signup",
            label="hxxps://bitprofit-india[.]xyz/signup",
        ),
    ]
    report = build_report(inputs(identifiers=identifiers), NOW)

    assert fact_check("The offer came from technova-careers.in.", report)
    assert fact_check("Victims were sent to bitprofit-india.xyz to sign up.", report)
    assert not fact_check("It also used technova-jobs.in for payments.", report)
    assert not fact_check("A second page, technova-careers.in/pay, took the fee.", report)


def test_fact_check_accepts_identifiers_from_the_report_actions() -> None:
    report = build_report(inputs(), NOW)

    assert any("cybercrime.gov.in" in a for a in report.recommended_actions)
    assert fact_check("If money was sent, report it at cybercrime.gov.in.", report)


async def test_unicode_hyphens_in_a_reported_domain_are_normalised_and_pass() -> None:
    domain = ReportIdentifier(
        type="Domain", value="bitprofit-india.xyz", label="bitprofit-india.xyz"
    )
    report = build_report(inputs(identifiers=[domain]), NOW)
    llm = fake_llm({"summary": f"The site bitprofit{chr(0x2011)}india.xyz asked for a deposit."})

    result = await write_narrative(llm, report)

    assert result.narrative_source == "llm"
    assert result.narrative == "The site bitprofit-india.xyz asked for a deposit."


async def test_llm_narrative_is_used_when_it_passes_the_check() -> None:
    report = build_report(inputs(), NOW)
    llm = fake_llm({"summary": "The message requests a fee; the case is at social engineering."})

    result = await write_narrative(llm, report)

    assert result.narrative_source == "llm"
    assert result.narrative_model == "fake-model"
    assert llm.requests[0]["model"] == "vx-narrate"  # type: ignore[attr-defined]


async def test_invented_facts_are_regenerated_once_then_the_template_is_kept() -> None:
    report = build_report(inputs(), NOW)
    llm = fake_llm({"summary": "Money went to +91 91234 56789."})

    result = await write_narrative(llm, report)

    assert len(llm.requests) == 2  # type: ignore[attr-defined]
    assert result.narrative_source == "template"
    assert result.narrative == report.narrative


async def test_offline_keeps_the_template() -> None:
    report = build_report(inputs(), NOW)

    assert (await write_narrative(fake_llm(None), report)).narrative_source == "template"


def test_narrative_facts_stay_compact_for_a_large_report() -> None:
    many = [
        claim(f"Claim number {i} with a fairly long statement", "INFERRED", "HIGH", 0.7)
        for i in range(40)
    ]
    report = build_report(inputs(claims=many), NOW)

    facts = report_facts(report)

    assert len(facts) < MAX_INPUT_CHARS
    assert "Social engineering (confidence 0.93)" in facts
