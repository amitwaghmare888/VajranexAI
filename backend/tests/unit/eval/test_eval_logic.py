"""Sequence truth, baselines and ablation-mode signal selection."""

from app.core.schemas import AgentFinding, Signal, StageHint
from eval.baselines import keyword_flags, lifecycle_successor
from eval.dataset import StageSequence
from eval.harness import Captured
from eval.modes import isolated, used
from eval.sequences import prefixes

SEQUENCE = StageSequence.model_validate(
    {
        "id": "t",
        "language": "en",
        "scam_type": "kyc_phishing",
        "source": "test",
        "scammer": "Bank",
        "victim": "Me",
        "messages": [
            {"from": "scammer", "text": "Your account is blocked.", "stages": ["S1", "S5"]},
            {"from": "victim", "text": "Why?", "stages": []},
            {"from": "scammer", "text": "Open http://x.example/kyc", "stages": ["S3"]},
            {"from": "scammer", "text": "Your bank is calling again.", "stages": ["S5"]},
            {"from": "scammer", "text": "Share the OTP and pay Rs 10.", "stages": ["S4", "S7"]},
        ],
    }
)


def test_prefix_truth_follows_the_lifecycle_order() -> None:
    points = prefixes(SEQUENCE)

    assert [p.k for p in points] == [1, 3, 4, 5]
    first = points[0]
    assert first.current == "S5_IMPERSONATION"  # latest in lifecycle order, not in time
    assert first.next_stages == ["S3_PHISHING_DELIVERY"]
    # After message 3 the next new stages skip the repeated S5 message.
    assert points[1].next_stages == ["S4_CREDENTIAL_HARVEST", "S7_FINANCIAL_EXPLOITATION"]
    assert points[-1].next_stages == []
    assert points[1].chat.count("\n") == 3
    assert "Bank: Open http://x.example/kyc" in points[1].chat


def test_lifecycle_successor_skips_reached_stages() -> None:
    assert lifecycle_successor("S2_SOCIAL_ENGINEERING", ["S3_PHISHING_DELIVERY"]) == [
        "S4_CREDENTIAL_HARVEST",
        "S5_IMPERSONATION",
    ]
    assert lifecycle_successor(None, []) == ["S1_INITIAL_CONTACT", "S2_SOCIAL_ENGINEERING"]
    assert lifecycle_successor("S8_MONEY_MOVEMENT", []) == []


def test_keyword_filter_matches_whole_words_only() -> None:
    assert keyword_flags(["You WON a prize", "winsome weather", "क्लेम करें"]) == [
        True,
        False,
        False,
    ]


def _signal(name: str, artifact: str, confidence: float = 0.9) -> Signal:
    return Signal(
        name=name,
        family="lexical",
        severity="HIGH",
        confidence=confidence,
        detail=name,
        artifact_id=artifact,
    )


def _hint(stage: str, artifact: str) -> StageHint:
    return StageHint(stage=stage, confidence=0.95, reason=stage, artifact_ids=[artifact])  # type: ignore[arg-type]


def _captured() -> Captured:
    text = AgentFinding(
        agent="text_agent",
        evidence_id="e",
        tool_run_ids=[],
        entities=[],
        relations=[],
        summary="",
        signals=[_signal("pattern:otp_request", "p1"), _signal("decide:urgency", "d1", 0.4)],
        stage_hints=[_hint("S4_CREDENTIAL_HARVEST", "p1"), _hint("S2_SOCIAL_ENGINEERING", "d2")],
    )
    url = AgentFinding(
        agent="url_agent",
        evidence_id="e",
        tool_run_ids=[],
        entities=[],
        relations=[],
        summary="",
        signals=[_signal("ti_url:virustotal", "t1")],
        stage_hints=[_hint("S3_PHISHING_DELIVERY", "t1")],
    )
    return Captured([text, url], [], None, [], {}, {}, 0.0)  # type: ignore[arg-type]


def test_modes_select_signals_and_hints_by_family() -> None:
    captured = _captured()

    signals_a, hints_a = used(captured, frozenset({"pattern"}))
    signals_b, hints_b = used(captured, frozenset({"pattern", "decision"}))
    signals_c, hints_c = used(captured, frozenset({"pattern", "decision", "url"}))

    assert [s.name for s in signals_a] == ["pattern:otp_request"]
    assert [h.stage for h in hints_a] == ["S4_CREDENTIAL_HARVEST"]
    assert [s.name for s in signals_b] == ["pattern:otp_request", "decide:urgency"]
    assert [h.stage for h in hints_b] == ["S4_CREDENTIAL_HARVEST", "S2_SOCIAL_ENGINEERING"]
    assert len(signals_c) == 3
    assert hints_c[-1].stage == "S3_PHISHING_DELIVERY"


def test_isolated_risk_ignores_weak_signals() -> None:
    weak = _signal("decide:urgency", "d1", 0.4)

    assert isolated([weak], []).risk == "LOW"
    assert not isolated([weak], []).scam
    strong = isolated(
        [_signal("pattern:otp_request", "p1")], [_hint("S4_CREDENTIAL_HARVEST", "p1")]
    )
    assert strong.risk == "HIGH"
    assert strong.scam
    assert strong.current == "S4_CREDENTIAL_HARVEST"
