"""Operational health probes at the root (`/health/*`), outside `/api/v1` and the OpenAPI schema."""

from fastapi import APIRouter, Response, status

from app.api.deps import HealthServiceDep
from app.api.dto.health import ComponentCheckOut, LiveResponse, ReadyResponse

router = APIRouter(prefix="/health", tags=["health"], include_in_schema=False)

_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/live")
def live(service: HealthServiceDep, response: Response) -> LiveResponse:
    """Return 200 while the process is up. Never checks dependencies."""
    response.headers.update(_NO_STORE)
    service.is_alive()
    return LiveResponse(status="ok")


@router.get("/ready", response_model_exclude_none=True)
async def ready(service: HealthServiceDep, response: Response) -> ReadyResponse:
    """Return 200 when required dependencies are reachable, otherwise 503 with per-check detail.

    Optional checks (LLM gateway, decision model) are reported but never cause a 503.
    """
    response.headers.update(_NO_STORE)
    report = await service.readiness()
    if not report.is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadyResponse(
        status="ready" if report.is_ready else "not_ready",
        checks={
            name: ComponentCheckOut(
                status=check.status, detail=check.detail, optional=check.optional or None
            )
            for name, check in report.checks.items()
        },
    )
