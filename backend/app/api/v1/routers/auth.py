"""`/api/v1/auth`: CSRF token, sign up, sign in, refresh, sign out and the current user.

Sessions live in httpOnly cookies (see app/api/cookies.py); response bodies never contain tokens.
"""

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.cookies import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    clear_session_cookies,
    set_csrf_cookie,
    set_session_cookies,
)
from app.api.deps import (
    AuthServiceDep,
    ClientIpDep,
    CsrfTokensDep,
    CurrentPrincipal,
    SettingsDep,
)
from app.api.v1.dto.auth import (
    AccountOut,
    CsrfTokenOut,
    LoginRequest,
    PasswordChangeRequest,
    SessionOut,
    SignupRequest,
    WorkspaceOut,
)
from app.services.auth_service import Account, AuthResult


def _no_store(response: Response) -> None:
    """Auth responses describe a session: never cache them."""
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(_no_store)])


@router.get("/csrf")
def csrf_token(csrf: CsrfTokensDep, settings: SettingsDep, response: Response) -> CsrfTokenOut:
    """Issue a CSRF token (body) and its matching cookie."""
    token = csrf.issue()
    set_csrf_cookie(response, token, secure=settings.cookie_secure)
    return CsrfTokenOut(csrf_token=token)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(
    body: SignupRequest,
    auth: AuthServiceDep,
    ip: ClientIpDep,
    settings: SettingsDep,
    response: Response,
) -> AccountOut:
    """Create a workspace with the caller as its admin and sign them in."""
    result = auth.signup(
        name=body.name,
        email=body.email,
        password=body.password,
        workspace_name=body.workspace_name,
        ip=ip,
    )
    return _start_session(response, result, secure=settings.cookie_secure)


@router.post("/login")
def login(
    body: LoginRequest,
    auth: AuthServiceDep,
    ip: ClientIpDep,
    settings: SettingsDep,
    response: Response,
) -> AccountOut:
    """Sign in. Failures return a generic 401; too many attempts return 429."""
    result = auth.login(email=body.email, password=body.password, ip=ip)
    return _start_session(response, result, secure=settings.cookie_secure)


@router.post("/refresh")
def refresh(
    request: Request,
    auth: AuthServiceDep,
    ip: ClientIpDep,
    settings: SettingsDep,
    response: Response,
) -> AccountOut:
    """Rotate the refresh cookie and issue a new access cookie."""
    result = auth.refresh(request.cookies.get(REFRESH_COOKIE), ip=ip)
    return _start_session(response, result, secure=settings.cookie_secure)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request, auth: AuthServiceDep, ip: ClientIpDep, settings: SettingsDep
) -> Response:
    """Revoke the session and clear its cookies. Succeeds even without a session."""
    auth.logout(request.cookies.get(REFRESH_COOKIE), ip=ip)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.headers["Cache-Control"] = "no-store"
    clear_session_cookies(response, secure=settings.cookie_secure)
    return response


@router.post("/password")
def change_password(
    body: PasswordChangeRequest,
    principal: CurrentPrincipal,
    auth: AuthServiceDep,
    ip: ClientIpDep,
    settings: SettingsDep,
    response: Response,
) -> AccountOut:
    """Change your own password (the current one is required). Every other session is signed
    out at once; this one continues with new cookies. Audited."""
    result = auth.change_password(
        principal, current=body.current_password, new=body.new_password, ip=ip
    )
    return _start_session(response, result, secure=settings.cookie_secure)


@router.get("/session")
def session(request: Request, auth: AuthServiceDep) -> SessionOut:
    """Whether the caller is signed in, always with status 200 (keeps the console clean)."""
    account = auth.session_account(request.cookies.get(ACCESS_COOKIE))
    if account is None:
        return SessionOut(authenticated=False, can_refresh=REFRESH_COOKIE in request.cookies)
    return SessionOut(authenticated=True, account=_account_out(account))


@router.get("/me")
def me(principal: CurrentPrincipal, auth: AuthServiceDep) -> AccountOut:
    """The signed-in user and their workspace; 401 when there is no valid session."""
    return _account_out(auth.account(principal))


def _start_session(response: Response, result: AuthResult, *, secure: bool) -> AccountOut:
    tokens = result.tokens
    set_session_cookies(
        response,
        access_token=tokens.access_token,
        access_expires_at=tokens.access_expires_at,
        refresh_token=tokens.refresh_token,
        refresh_expires_at=tokens.refresh_expires_at,
        secure=secure,
    )
    return _account_out(result.account)


def _account_out(account: Account) -> AccountOut:
    return AccountOut(
        id=account.user_id,
        email=account.email,
        name=account.name,
        role=account.role,
        workspace=WorkspaceOut(id=account.workspace_id, name=account.workspace_name),
    )
