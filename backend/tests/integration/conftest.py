"""Auth test helpers: a migrated-schema database, seeded users and a CSRF-aware client."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlmodel import Session, SQLModel

from app.core.security import PasswordHasher
from app.repositories.models import Role
from app.repositories.users import UserRepository
from app.repositories.workspaces import WorkspaceRepository
from tests.helpers import stamp_head

PASSWORD = "correct horse battery"
CSRF_HEADER = "X-CSRF-Token"


@dataclass(frozen=True)
class SeededUser:
    id: str
    email: str
    workspace_id: str
    role: Role


class UserFactory(Protocol):
    def __call__(
        self, email: str, role: Role = ..., workspace_id: str | None = ...
    ) -> SeededUser: ...


class ApiClient:
    """Wraps TestClient: fetches a CSRF token once and sends it on every unsafe request."""

    def __init__(self, client: TestClient) -> None:
        self.http = client
        token = client.get("/api/v1/auth/csrf").json()["csrf_token"]
        self.csrf = str(token)

    def get(self, url: str) -> Response:
        return self.http.get(url)

    def post(self, url: str, json: object | None = None) -> Response:
        return self.http.post(url, json=json, headers={CSRF_HEADER: self.csrf})

    def put(self, url: str, json: object | None = None) -> Response:
        return self.http.put(url, json=json, headers={CSRF_HEADER: self.csrf})

    def patch(self, url: str, json: object | None = None) -> Response:
        return self.http.patch(url, json=json, headers={CSRF_HEADER: self.csrf})

    def delete(self, url: str) -> Response:
        return self.http.delete(url, headers={CSRF_HEADER: self.csrf})

    def upload(self, url: str, filename: str, data: bytes) -> Response:
        """Multipart upload of one file in the `file` field."""
        files = {"file": (filename, data)}
        return self.http.post(url, files=files, headers={CSRF_HEADER: self.csrf})

    def login(self, email: str, password: str = PASSWORD) -> Response:
        return self.post("/api/v1/auth/login", {"email": email, "password": password})

    def cookie(self, name: str) -> str | None:
        for cookie in self.http.cookies.jar:
            if cookie.name == name:
                return cookie.value
        return None

    def refresh_with(self, refresh_token: str) -> Response:
        """Refresh presenting exactly `refresh_token` (a second tab, or a stolen copy).

        An explicit Cookie header replaces the cookie jar for this request.
        """
        return self.http.post(
            "/api/v1/auth/refresh",
            headers={
                CSRF_HEADER: self.csrf,
                "Cookie": f"vx_refresh={refresh_token}; vx_csrf={self.csrf}",
            },
        )


@pytest.fixture
def db(app: FastAPI, client: TestClient) -> Iterator[Session]:
    """Session on the app's engine, with tables created and stamped at the migration head
    (the client fixture starts the app)."""
    SQLModel.metadata.create_all(app.state.engine)
    stamp_head(app.state.engine)
    with Session(app.state.engine) as session:
        yield session


@pytest.fixture
def api(client: TestClient, db: Session) -> ApiClient:
    return ApiClient(client)


@pytest.fixture
def make_user(db: Session, app: FastAPI) -> UserFactory:
    """Factory: create a user (and a new workspace unless one is given)."""
    hasher: PasswordHasher = app.state.password_hasher
    password_hash = hasher.hash(PASSWORD)

    def factory(
        email: str, role: Role = "investigator", workspace_id: str | None = None
    ) -> SeededUser:
        if workspace_id is None:
            workspace_id = WorkspaceRepository(db).create(name=f"WS of {email}").id
        user = UserRepository(db).create(
            workspace_id=workspace_id,
            email=email,
            name=email.split("@")[0],
            password_hash=password_hash,
            role=role,
        )
        db.commit()
        return SeededUser(id=user.id, email=email, workspace_id=workspace_id, role=role)

    return factory
