"""Shared pytest fixtures."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from app.core.config import Settings
from app.infra.cache import ResponseCache
from app.infra.database import create_db_engine
from app.main import create_app
from app.repositories import models  # noqa: F401 - registers the tables

TEST_JWT_SECRET = "test-secret-" + "x" * 40


class FakeClock:
    """Controllable wall clock. Starts at the real current time so cookie expiry in the test
    client's cookie jar (which uses real time) stays consistent with the server's view."""

    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Isolated settings: temp SQLite file, fixed signing key, no `.env` influence."""
    return Settings(
        _env_file=None,
        app_env="test",
        log_format="console",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        jwt_secret=TEST_JWT_SECRET,
        # Offline, whatever the developer's environment says: tests never call a real gateway.
        llm_enabled=False,
        use_fixtures=False,  # a test that wants fixtures says so
        decide_backend="rules",
        upload_dir=tmp_path / "uploads",
    )


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def app(settings: Settings, clock: FakeClock) -> FastAPI:
    return create_app(settings, clock=clock)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """Test client with the app lifespan (startup/shutdown) running."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def response_cache(tmp_path: Path) -> Iterator[ResponseCache]:
    """A response cache on its own temporary SQLite database (tables created from the models)."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'cache.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield ResponseCache(engine)
    engine.dispose()
