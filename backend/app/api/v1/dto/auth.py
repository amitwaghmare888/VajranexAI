"""Request and response bodies for `/api/v1/auth`."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from pydantic_core import PydanticCustomError

from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, PASSWORD_POLICY_MESSAGE
from app.repositories.models import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH


def _password_policy(value: str) -> str:
    """Same rule and message as the frontend zod schema (features/auth/schemas.ts)."""
    if not PASSWORD_MIN_LENGTH <= len(value) <= PASSWORD_MAX_LENGTH:
        raise PydanticCustomError("password_policy", PASSWORD_POLICY_MESSAGE)
    return value


NewPassword = Annotated[str, AfterValidator(_password_policy)]
DisplayName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH)
]
Email = Annotated[EmailStr, Field(max_length=EMAIL_MAX_LENGTH)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignupRequest(_Request):
    """Create a new workspace and its first (admin) user."""

    name: DisplayName
    email: Email
    password: NewPassword
    workspace_name: DisplayName


class LoginRequest(_Request):
    """Credentials. The upper bound stops oversized inputs reaching the password hasher."""

    email: Email
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


class PasswordChangeRequest(_Request):
    """The current password (bounded like sign-in) and a new one under the sign-up policy."""

    current_password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)
    new_password: NewPassword


class WorkspaceOut(BaseModel):
    id: str
    name: str


class AccountOut(BaseModel):
    """The signed-in user and their workspace."""

    id: str
    email: str
    name: str
    role: Literal["admin", "investigator", "viewer"]
    workspace: WorkspaceOut


class SessionOut(BaseModel):
    """Session state for the route guard; always 200, unlike `/auth/me`.

    `can_refresh` is true when a refresh cookie was sent with a missing or expired access
    token: the client should `POST /auth/refresh` once and ask again. It only reports that
    the cookie is present, not that it is valid.
    """

    authenticated: bool
    can_refresh: bool = False
    account: AccountOut | None = None


class CsrfTokenOut(BaseModel):
    """Echo this value in the `X-CSRF-Token` header of every POST, PUT, PATCH and DELETE."""

    csrf_token: str
