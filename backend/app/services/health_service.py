"""Liveness and readiness use cases."""

import asyncio
from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.decide.service import DecisionStatus
from app.infra.llm_probe import ProbeResult
from app.tools.ocr import OcrEngine

CheckStatus = Literal["ok", "fail", "disabled", "unavailable"]


class DatabasePinger(Protocol):
    """Anything that can report database reachability (see `app.infra.database.DatabaseProbe`)."""

    def ping(self) -> str | None:
        """Return None when healthy, otherwise a short error description."""
        ...


class MigrationStatus(Protocol):
    """See `app.infra.migrations.MigrationCheck`."""

    def problem(self) -> str | None: ...


class GatewayProber(Protocol):
    """Anything that reports LLM gateway status (see `app.infra.llm_probe.LlmGatewayProbe`)."""

    async def check(self) -> ProbeResult: ...


@dataclass(frozen=True, slots=True)
class ComponentCheck:
    """Outcome of one readiness check. Optional checks never make the app not ready."""

    status: CheckStatus
    detail: str | None = None
    optional: bool = False


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    """Aggregated readiness: ready when every required check passed."""

    checks: dict[str, ComponentCheck] = field(default_factory=dict)

    @property
    def is_ready(self) -> bool:
        """True when all required checks report `ok`; optional ones are informational."""
        return all(check.status == "ok" for check in self.checks.values() if not check.optional)


class HealthService:
    """Answers "is the process alive" and "can it serve traffic".

    Args:
        database: Required: the provenance database (reachable, and at the migration head
            when `migrations` is given).
        llm_gateway: Optional: OmniRoute. Offline mode is a supported state, so it never fails
            readiness.
        decision: Optional: status of the decision layer (rules, Laya or LLM).
    """

    def __init__(
        self,
        database: DatabasePinger,
        llm_gateway: GatewayProber | None = None,
        decision: DecisionStatus | None = None,
        ocr: OcrEngine | Literal["unchecked"] | None = "unchecked",
        migrations: MigrationStatus | None = None,
    ) -> None:
        self._database = database
        self._migrations = migrations
        self._llm_gateway = llm_gateway
        self._decision = decision
        self._ocr = ocr

    @property
    def decision_status(self) -> DecisionStatus | None:
        return self._decision

    def is_alive(self) -> bool:
        """Liveness never touches dependencies: reaching this code means the process is up."""
        return True

    async def readiness(self) -> ReadinessReport:
        """Check the database (required) and report optional dependencies alongside."""
        db_error = await asyncio.to_thread(self._database.ping)
        if db_error is None and self._migrations is not None:
            db_error = await asyncio.to_thread(self._migrations.problem)
        checks = {
            "database": ComponentCheck(status="ok")
            if db_error is None
            else ComponentCheck(status="fail", detail=db_error)
        }
        gateway: ProbeResult | None = None
        if self._llm_gateway is not None:
            gateway = await self._llm_gateway.check()
            checks["llm_gateway"] = ComponentCheck(gateway.status, gateway.detail, optional=True)
        if self._decision is not None:
            checks["decision_model"] = decision_check(self._decision, gateway)
        if self._ocr != "unchecked":
            checks["ocr"] = ocr_check(self._ocr)
        return ReadinessReport(checks=checks)


def ocr_check(engine: OcrEngine | None) -> ComponentCheck:
    """Local OCR: Tesseract with its languages, or unavailable (screenshots keep their hash,
    their text is not read)."""
    if engine is None:
        return ComponentCheck(
            "unavailable", "Tesseract not installed; screenshot text is not read", optional=True
        )
    missing = "" if "hin" in engine.languages else " (Hindi data not installed)"
    return ComponentCheck("ok", f"Tesseract, languages {engine.lang}{missing}", optional=True)


def decision_check(status: DecisionStatus, gateway: ProbeResult | None) -> ComponentCheck:
    """Readiness of the configured decision backend; rules is always there, so it is `disabled`."""
    if status.configured == "rules":
        return ComponentCheck("disabled", "rules backend (no model configured)", optional=True)
    if status.configured == "laya":
        if status.active == "laya":
            revision = (status.revision or "")[:7]
            name = (status.model or "laya").rsplit("/", 1)[-1]
            return ComponentCheck("ok", f"{name} @ {revision}", optional=True)
        reason = status.detail or "model not loaded"
        return ComponentCheck("unavailable", f"{reason}; answering with rules", optional=True)
    # LLM backend: usable exactly when the gateway is.
    if gateway is not None and gateway.status == "ok":
        return ComponentCheck("ok", f"LLM via {status.model}", optional=True)
    return ComponentCheck(
        "unavailable", "LLM gateway not available; answering with rules", optional=True
    )
