"""Health probes: liveness, readiness and the 503 path."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_health_service
from app.services.health_service import HealthService


class _FailingDatabase:
    def ping(self) -> str | None:
        return "OperationalError"


def test_live_returns_ok(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_ready_reports_database_ok(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": {"status": "ok"}}}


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
