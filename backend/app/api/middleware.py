"""HTTP middleware: request correlation, access logging, security headers and CSRF checks."""

import hmac
import re
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.api.cookies import CSRF_COOKIE, CSRF_HEADER
from app.api.problem import problem_response
from app.core.security import CsrfTokens

REQUEST_ID_HEADER = "X-Request-ID"
# Accept a caller-supplied id only if it is short and harmless to echo into logs and headers.
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
_CSRF_PROTECTED_PREFIX = "/api/"

logger = structlog.get_logger("app.access")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns a request id, binds it to structlog context, and writes one access log line."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _SAFE_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000, 1)

        response.headers[REQUEST_ID_HEADER] = request_id
        for header, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)

        logger.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )
        return response


class CsrfMiddleware(BaseHTTPMiddleware):
    """Rejects state-changing `/api/` requests unless the CSRF header matches the CSRF cookie.

    Signed double-submit: the header must equal the cookie and carry a valid signature. A
    cross-site form or `fetch` cannot read the token or set a custom header, so it fails with 403.
    This covers sign-in and sign-up as well (prevents login CSRF).
    """

    def __init__(self, app: ASGIApp, *, csrf: CsrfTokens) -> None:
        super().__init__(app)
        self._csrf = csrf

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method in _SAFE_METHODS or not request.url.path.startswith(
            _CSRF_PROTECTED_PREFIX
        ):
            return await call_next(request)
        cookie = request.cookies.get(CSRF_COOKIE, "")
        header = request.headers.get(CSRF_HEADER, "")
        if (
            cookie
            and hmac.compare_digest(cookie.encode(), header.encode())
            and self._csrf.is_valid(cookie)
        ):
            return await call_next(request)
        logger.warning("csrf_rejected", method=request.method, path=request.url.path)
        return problem_response(
            request,
            status=403,
            code="csrf_failed",
            title="CSRF check failed",
            detail="Missing or invalid CSRF token. Reload the page and try again.",
        )
