"""SIM swap simulation (KAVACH port): order, timing, risk scores, reproducibility."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.tools.telecom_sim import TelecomEvent, rule_confidence, simulate_sim_swap

START = datetime(2026, 9, 28, 4, 30, tzinfo=UTC)
PHONE = "+919812345678"


def test_kavach_demo_sequence_with_its_cumulative_risk() -> None:
    events = simulate_sim_swap(PHONE, START)

    assert [(e.event, e.rule, e.severity, e.risk_score) for e in events] == [
        ("SIM_CHANGE_DETECTED", "NEW_SIM_SERIAL", "HIGH", 40),
        ("DEVICE_CHANGE", "DEVICE_MISMATCH", "HIGH", 65),
        ("LOCATION_ANOMALY", "LOCATION_JUMP", "HIGH", 95),
        ("OTP_REQUEST", "RAPID_OTP_REQUEST", "CRITICAL", 99),  # 135 capped at 99
    ]
    assert all(e.simulated and e.phone == PHONE for e in events)
    otp, sim = events[3], events[0]
    assert otp.occurred_at - sim.occurred_at < timedelta(minutes=5)
    assert events[0].device_id != events[1].device_id == events[3].device_id
    assert [e.location for e in events] == ["Surat, Gujarat"] * 2 + ["Mumbai, Maharashtra"] * 2


def test_a_simulation_is_reproducible_and_its_record_round_trips() -> None:
    first, again = simulate_sim_swap(PHONE, START), simulate_sim_swap(PHONE, START)

    assert [e.to_text() for e in first] == [e.to_text() for e in again]
    assert TelecomEvent.model_validate_json(first[0].to_text()) == first[0]
    assert simulate_sim_swap(PHONE, START + timedelta(days=1))[0].device_id != first[0].device_id


def test_only_simulated_records_are_accepted() -> None:
    record = simulate_sim_swap(PHONE, START)[0].model_dump(mode="json")

    with pytest.raises(ValidationError):
        TelecomEvent.model_validate({**record, "simulated": False})
    with pytest.raises(ValidationError):
        TelecomEvent.model_validate({**record, "rule": "SOMETHING_ELSE"})


def test_rule_weights_become_confidences() -> None:
    assert [rule_confidence(r) for r in ("NEW_SIM_SERIAL", "DEVICE_MISMATCH")] == [0.75, 0.65]
    assert [rule_confidence(r) for r in ("LOCATION_JUMP", "RAPID_OTP_REQUEST")] == [0.7, 0.8]
