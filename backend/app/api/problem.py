"""RFC 9457 problem+json responses for every error the API returns."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError, ProgrammingError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError, RateLimited

PROBLEM_MEDIA_TYPE = "application/problem+json"

logger = structlog.get_logger(__name__)


class ProblemDetail(BaseModel):
    """RFC 9457 problem document, extended with a stable `code` and the `request_id`."""

    type: str
    title: str
    status: int
    code: str
    detail: str | None = None
    instance: str | None = None
    request_id: str | None = None
    errors: list[dict[str, Any]] | None = None


def problem_response(
    request: Request,
    *,
    status: int,
    code: str,
    title: str,
    detail: str | None = None,
    errors: list[dict[str, Any]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build an `application/problem+json` response (also used by middleware)."""
    problem = ProblemDetail(
        type=f"urn:vajranex:problem:{code}",
        title=title,
        status=status,
        code=code,
        detail=detail,
        instance=request.url.path,
        request_id=getattr(request.state, "request_id", None),
        errors=errors,
    )
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=status,
        media_type=PROBLEM_MEDIA_TYPE,
        headers=headers,
    )


async def _handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101 - narrowing for the registered type
    logger.info("app_error", code=exc.code, status=exc.status)
    headers = (
        {"Retry-After": str(exc.retry_after_seconds)} if isinstance(exc, RateLimited) else None
    )
    return problem_response(
        request,
        status=exc.status,
        code=exc.code,
        title=exc.title,
        detail=exc.detail,
        headers=headers,
    )


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    # Echo only location, message and type: the rejected input may be raw evidence text.
    errors = [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return problem_response(
        request,
        status=422,
        code="request_validation_failed",
        title="Request validation failed",
        detail="One or more fields are invalid.",
        errors=errors,
    )


async def _handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    status = HTTPStatus(exc.status_code)
    detail = exc.detail if isinstance(exc.detail, str) and exc.detail != status.phrase else None
    return problem_response(
        request,
        status=status.value,
        code=status.name.lower(),
        title=status.phrase,
        detail=detail,
        headers=exc.headers,
    )


def _missing_table(exc: Exception) -> bool:
    """A query hit a table that does not exist: the database was never migrated (SQLite says
    "no such table", Postgres "relation ... does not exist")."""
    text = str(exc).lower()
    return isinstance(exc, (OperationalError, ProgrammingError)) and (
        "no such table" in text or ("relation" in text and "does not exist" in text)
    )


async def _handle_database_error(request: Request, exc: Exception) -> JSONResponse:
    if not _missing_table(exc):
        return await _handle_unexpected_error(request, exc)
    logger.error("database_not_migrated", error_type=type(exc).__name__)
    return problem_response(
        request,
        status=503,
        code="database_not_ready",
        title="Database not ready",
        detail="The database is not set up yet. Run `just migrate`, then try again.",
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_error", error_type=type(exc).__name__)
    return problem_response(
        request,
        status=500,
        code="internal_error",
        title="Internal server error",
        detail="An unexpected error occurred. Quote the request id when reporting it.",
    )


def install_exception_handlers(app: FastAPI) -> None:
    """Register handlers so every error response is `application/problem+json`."""
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)
    app.add_exception_handler(OperationalError, _handle_database_error)
    app.add_exception_handler(ProgrammingError, _handle_database_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
