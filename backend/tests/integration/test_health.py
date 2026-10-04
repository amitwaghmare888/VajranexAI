"""Health probes: liveness, readiness and the 503 path."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel

from app.api.deps import get_health_service
from app.decide.service import DecisionStatus
from app.infra.llm_probe import ProbeResult
from app.infra.migrations import NOT_MIGRATED, MigrationCheck
from app.services.health_service import HealthService, ocr_check
from app.tools.ocr import OcrEngine
from tests.helpers import stamp_head


class _FailingDatabase:
    def ping(self) -> str | None:
        return "OperationalError"


def test_live_returns_ok(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_ready_reports_database_ok_and_offline_optional_checks(
    client: TestClient, db: Session
) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    body = response.json()
    # OCR depends on whether this machine has Tesseract; either way it is optional.
    ocr = body["checks"].pop("ocr")
    assert ocr["optional"] is True
    assert ocr["status"] in ("ok", "unavailable")
    assert body == {
        "status": "ready",
        "checks": {
            "database": {"status": "ok"},
            "llm_gateway": {
                "status": "disabled",
                "detail": "Off: LLM_ENABLED is false (offline mode)",
                "optional": True,
            },
            "decision_model": {
                "status": "ok",
                "detail": "Keyword rules; no model to load",
                "optional": True,
            },
        },
    }


class _DownGateway:
    async def check(self) -> ProbeResult:
        return ProbeResult("unavailable", "Gateway unreachable (ConnectError)")


class _OkDatabase:
    def ping(self) -> str | None:
        return None


def test_unavailable_optional_checks_never_make_the_app_not_ready(
    app: FastAPI, client: TestClient
) -> None:
    status = DecisionStatus(
        configured="laya", active="rules", model=None, revision=None, detail="not installed"
    )
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        _OkDatabase(), llm_gateway=_DownGateway(), decision=status
    )

    response = client.get("/health/ready")

    assert response.status_code == 200
    checks = response.json()["checks"]
    assert checks["llm_gateway"]["status"] == "unavailable"
    assert checks["decision_model"] == {
        "status": "unavailable",
        "detail": "not installed; answering with rules",
        "optional": True,
    }


def test_ready_returns_503_when_database_fails(app: FastAPI, client: TestClient) -> None:
    app.dependency_overrides[get_health_service] = lambda: HealthService(_FailingDatabase())

    response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"] == {"status": "fail", "detail": "OperationalError"}


def test_health_routes_are_excluded_from_openapi(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert not any(path.startswith("/health") for path in paths)


def test_unknown_route_returns_problem_json(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["code"] == "not_found"
    assert body["instance"] == "/api/v1/does-not-exist"
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_ocr_readiness_names_the_languages_or_why_it_is_unavailable() -> None:
    assert ocr_check(None).status == "unavailable"
    assert ocr_check(OcrEngine("tesseract", ("eng", "hin", "osd"))).detail == (
        "Tesseract, languages eng+hin"
    )
    assert ocr_check(OcrEngine("tesseract", ("eng",))).detail == (
        "Tesseract, languages eng (Hindi data not installed)"
    )


def test_ready_says_how_to_fix_a_database_that_is_not_migrated(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["checks"]["database"] == {
        "status": "fail",
        "detail": "Database not migrated: run just migrate",
    }


def test_api_calls_on_an_unmigrated_database_say_how_to_fix_it(client: TestClient) -> None:
    """Signing in used to answer 500 "An unexpected error occurred" (QA-08)."""
    token = client.get("/api/v1/auth/csrf").json()["csrf_token"]

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "asha@example.com", "password": "correct horse battery"},
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "database_not_migrated"
    assert "just migrate" in body["detail"]


def test_the_migration_check_recovers_once_the_database_is_migrated(
    app: FastAPI, client: TestClient
) -> None:
    check = MigrationCheck(app.state.engine)

    assert check.problem() == NOT_MIGRATED
    SQLModel.metadata.create_all(app.state.engine)
    stamp_head(app.state.engine)
    assert check.problem() is None
