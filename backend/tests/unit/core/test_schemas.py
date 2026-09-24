"""AgentFinding and friends: the contract every agent returns."""

from typing import Any

import pytest
from pydantic import ValidationError

from app.core.schemas import AgentFinding, Entity, EvidenceItem, Relation, Signal, StageHint


def _finding(**overrides: Any) -> dict[str, Any]:
    phone = {"type": "Phone", "value": "+919876543210", "raw": "98765 43210"}
    message = {"type": "Message", "value": "msg-1", "raw": "KYC pending hai"}
    finding: dict[str, Any] = {
        "agent": "text_agent",
        "evidence_id": "ev-1",
        "tool_run_ids": ["run-1"],
        "entities": [phone, message],
        "relations": [{"src": phone, "rel": "MENTIONED_IN", "dst": message}],
        "signals": [
            {
                "name": "kyc_urgency",
                "family": "scam_patterns",
                "severity": "HIGH",
                "confidence": 0.8,
                "detail": "Urgent KYC request",
                "artifact_id": "art-1",
            }
        ],
        "stage_hints": [
            {
                "stage": "S2_SOCIAL_ENGINEERING",
                "confidence": 0.7,
                "reason": "Urgency and authority cues",
                "artifact_ids": ["art-1"],
            }
        ],
        "summary": "Urgent KYC scam message",
    }
    finding.update(overrides)
    return finding


def test_agent_finding_round_trips_through_json() -> None:
    finding = AgentFinding.model_validate(_finding())

    restored = AgentFinding.model_validate_json(finding.model_dump_json())

    assert restored == finding
    assert isinstance(restored.relations[0], Relation)
    assert isinstance(restored.signals[0], Signal)
    assert isinstance(restored.stage_hints[0], StageHint)
    assert restored.entities[0] == Entity(type="Phone", value="+919876543210", raw="98765 43210")


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"stage_hints": [{"stage": "S9_UNKNOWN"}]}, id="unknown-stage"),
        pytest.param({"entities": [{"type": "Car", "value": "x", "raw": "x"}]}, id="bad-entity"),
        pytest.param({"free_form": {"any": "dict"}}, id="extra-key"),
    ],
)
def test_agent_finding_rejects_invalid_input(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        AgentFinding.model_validate(_finding(**overrides))


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_signal_confidence_must_be_a_probability(confidence: float) -> None:
    signal = _finding()["signals"][0] | {"confidence": confidence}

    with pytest.raises(ValidationError):
        Signal.model_validate(signal)


def test_signal_rejects_unknown_severity() -> None:
    with pytest.raises(ValidationError):
        Signal.model_validate(_finding()["signals"][0] | {"severity": "SEVERE"})


def test_evidence_item_optional_fields_default_to_none() -> None:
    item = EvidenceItem(id="ev-1", case_id="c-1", kind="chat", sha256="0" * 64, source_name="a.txt")

    assert item.storage_path is None
    assert item.text is None
