"""Names, scopes and flags of the cookies the API sets.

All are httpOnly and SameSite=Lax, and Secure in production. The refresh cookie is scoped to the
auth routes, so it is only ever sent to refresh and logout. The CSRF cookie is httpOnly too: the
client learns the token from the body of `GET /api/v1/auth/csrf` and echoes it in `CSRF_HEADER`.
"""

from datetime import datetime

from starlette.responses import Response

ACCESS_COOKIE = "vx_access"
REFRESH_COOKIE = "vx_refresh"
CSRF_COOKIE = "vx_csrf"
CSRF_HEADER = "X-CSRF-Token"

ACCESS_COOKIE_PATH = "/api"
REFRESH_COOKIE_PATH = "/api/v1/auth"
CSRF_COOKIE_PATH = "/"
# The CSRF cookie outlives any single session; the client fetches a new one when it expires.
CSRF_COOKIE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60


def set_session_cookies(
    response: Response,
    *,
    access_token: str,
    access_expires_at: datetime,
    refresh_token: str,
    refresh_expires_at: datetime,
    secure: bool,
) -> None:
    """Attach both session cookies, expiring together with their tokens."""
    _set(response, ACCESS_COOKIE, access_token, ACCESS_COOKIE_PATH, access_expires_at, secure)
    _set(response, REFRESH_COOKIE, refresh_token, REFRESH_COOKIE_PATH, refresh_expires_at, secure)


def clear_session_cookies(response: Response, *, secure: bool) -> None:
    """Expire both session cookies (the attributes must match the ones they were set with)."""
    for name, path in ((ACCESS_COOKIE, ACCESS_COOKIE_PATH), (REFRESH_COOKIE, REFRESH_COOKIE_PATH)):
        response.delete_cookie(name, path=path, secure=secure, httponly=True, samesite="lax")


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
    """Attach the CSRF double-submit cookie."""
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=CSRF_COOKIE_MAX_AGE_SECONDS,
        path=CSRF_COOKIE_PATH,
        secure=secure,
        httponly=True,
        samesite="lax",
    )


def _set(
    response: Response, name: str, value: str, path: str, expires: datetime, secure: bool
) -> None:
    response.set_cookie(
        name,
        value,
        expires=expires,
        path=path,
        secure=secure,
        httponly=True,
        samesite="lax",
    )
