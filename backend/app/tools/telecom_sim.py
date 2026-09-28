# Adapted from KAVACH by Shlok Shah (github.com/shlokkokk/kavach), used with the author's permission. Re-implemented in Python for VAJRANEX AI.  # noqa: E501
"""SIM swap simulation (KAVACH `simEventSimulator.js` and `simswap.routes.js`, ported).

KAVACH's attacker panel injects anomalies into an in-memory sensor for a phone number and
scores them with its risk rules. VAJRANEX keeps the four anomalies of KAVACH's demo sequence
(SIM change, device switch, location jump, OTP flood), their rule weights and the cumulative
risk score, but produces timed `telecom_event` evidence records instead of socket events.
Everything here is synthetic: every record says `"simulated": true`, and nothing is looked up
at a carrier (KAVACH's carrier integrity scan is not ported). Device IDs and the SIM serial are
derived from the phone number and start time, so a simulation is reproducible.
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas import Severity

SIMULATOR = "telecom_sim/kavach-port-1"
BASE_RISK, MAX_RISK = 5, 99  # KAVACH: 5 + sum of the triggered rule weights, at most 99

RuleId = Literal["NEW_SIM_SERIAL", "DEVICE_MISMATCH", "LOCATION_JUMP", "RAPID_OTP_REQUEST"]
EventType = Literal["SIM_CHANGE_DETECTED", "DEVICE_CHANGE", "LOCATION_ANOMALY", "OTP_REQUEST"]


@dataclass(frozen=True, slots=True)
class SimRule:
    weight: int  # KAVACH RISK_RULES weight
    description: str
    event: EventType
    severity: Severity
    minutes: int  # when the event happens, after the simulated start


# KAVACH's demo sequence, in order. The OTP flood falls within KAVACH's 5-minute window after
# the SIM change.
RULES: dict[RuleId, SimRule] = {
    "NEW_SIM_SERIAL": SimRule(35, "SIM serial changed", "SIM_CHANGE_DETECTED", "HIGH", 0),
    "DEVICE_MISMATCH": SimRule(25, "New device fingerprint", "DEVICE_CHANGE", "HIGH", 1),
    "LOCATION_JUMP": SimRule(30, "Location jumped over 100 km", "LOCATION_ANOMALY", "HIGH", 2),
    "RAPID_OTP_REQUEST": SimRule(
        40, "OTPs requested within 5 minutes of a SIM change", "OTP_REQUEST", "CRITICAL", 3
    ),
}
HOME, AWAY = "Surat, Gujarat", "Mumbai, Maharashtra"  # KAVACH's jump: 270 km


class TelecomEvent(BaseModel):
    """One simulated telecom event. Its JSON is the evidence text (and what is hashed)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    simulated: Literal[True]
    generator: str = Field(max_length=64)
    event: EventType
    rule: RuleId
    severity: Severity
    phone: str = Field(max_length=20)  # E.164
    occurred_at: datetime
    device_id: str = Field(max_length=32)
    sim_serial: str = Field(max_length=32)
    location: str = Field(max_length=64)
    description: str = Field(max_length=300)
    risk_score: int = Field(ge=0, le=MAX_RISK)

    def to_text(self) -> str:
        return self.model_dump_json(indent=2)


def rule_confidence(rule: RuleId) -> float:
    """KAVACH weight to a signal confidence: 25 -> 0.65, 35 -> 0.75, 40 -> 0.80."""
    return round(0.4 + RULES[rule].weight / 100, 2)


def simulate_sim_swap(phone: str, start: datetime) -> list[TelecomEvent]:
    """The four events of a SIM swap on `phone` (E.164), from `start` (timezone-aware)."""
    digest = hashlib.sha256(f"{phone}|{start.isoformat()}".encode()).hexdigest()
    old_device, new_device = f"DEV-{digest[:6].upper()}", f"DEV-{digest[6:12].upper()}"
    old_serial = "8991" + str(int(digest[12:28], 16) % 10**16).zfill(16)
    new_serial = "8991" + str(int(digest[28:44], 16) % 10**16).zfill(16)
    descriptions: dict[RuleId, str] = {
        "NEW_SIM_SERIAL": (
            f"SIM serial changed from {old_serial} to {new_serial}. The carrier flagged an "
            "unauthorised SIM replacement request."
        ),
        "DEVICE_MISMATCH": (
            f"New device detected. Old: {old_device}, new: {new_device}. IMEI hash mismatch."
        ),
        "LOCATION_JUMP": (
            "Location jumped from Surat to Mumbai (270 km) within a minute. Physically "
            "impossible travel."
        ),
        "RAPID_OTP_REQUEST": (
            "5 OTPs requested for a bank login within 3 minutes of the SIM change, from an "
            "unrecognised session."
        ),
    }
    events, triggered = [], 0
    for rule_id, rule in RULES.items():
        triggered += rule.weight
        events.append(
            TelecomEvent(
                simulated=True,
                generator=SIMULATOR,
                event=rule.event,
                rule=rule_id,
                severity=rule.severity,
                phone=phone,
                occurred_at=start + timedelta(minutes=rule.minutes),
                device_id=old_device if rule_id == "NEW_SIM_SERIAL" else new_device,
                sim_serial=new_serial,
                location=AWAY if rule.minutes >= RULES["LOCATION_JUMP"].minutes else HOME,
                description=descriptions[rule_id],
                risk_score=min(MAX_RISK, BASE_RISK + triggered),
            )
        )
    return events
