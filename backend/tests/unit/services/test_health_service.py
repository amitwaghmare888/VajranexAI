"""Readiness aggregation and the decision-model check labels."""

from app.decide.service import DecisionStatus
from app.infra.llm_probe import ProbeResult
from app.services.health_service import ComponentCheck, ReadinessReport, decision_check

REVISION = "e4e9ddf21a7b1903b7acffd8814ad4307bf63a67"


def _status(configured: str, active: str, **extra: str | None) -> DecisionStatus:
    return DecisionStatus(
        configured=configured,  # type: ignore[arg-type]
        active=active,  # type: ignore[arg-type]
        model=extra.get("model"),
        revision=extra.get("revision"),
        detail=extra.get("detail"),
    )


def test_optional_checks_do_not_affect_readiness() -> None:
    report = ReadinessReport(
        checks={
            "database": ComponentCheck("ok"),
            "llm_gateway": ComponentCheck("unavailable", optional=True),
        }
    )

    assert report.is_ready is True
    assert ReadinessReport(checks={"database": ComponentCheck("fail")}).is_ready is False


def test_loaded_laya_reports_the_checkpoint_and_short_revision() -> None:
    status = _status("laya", "laya", model="convaiinnovations/laya-multilingual", revision=REVISION)

    check = decision_check(status, None)

    assert (check.status, check.detail) == ("ok", "laya-multilingual @ e4e9ddf")


def test_llm_backend_follows_the_gateway() -> None:
    status = _status("llm", "llm", model="vx-extract")

    assert decision_check(status, ProbeResult("ok")).detail == "LLM via vx-extract"
    assert decision_check(status, ProbeResult("disabled")).status == "unavailable"
