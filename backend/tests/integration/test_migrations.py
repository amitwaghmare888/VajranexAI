"""The Alembic migrations build exactly the schema the SQLModel tables describe."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlmodel import SQLModel

from alembic import command
from app.core.config import BACKEND_ROOT, get_settings
from app.infra.database import create_db_engine
from app.repositories import models  # noqa: F401 - registers the tables

PROVENANCE_TABLES = {
    "cases",
    "evidence",
    "tool_runs",
    "artifacts",
    "claims",
    "claim_support",
    "anomalies",
    "audit_log",
}


@pytest.fixture
def database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Point Alembic's env.py (which reads settings) at a temporary database."""
    url = f"sqlite:///{(tmp_path / 'migrations.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    yield url
    get_settings.cache_clear()


def _alembic_config() -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    return config


def test_upgrade_matches_models_and_downgrade_cleans_up(database_url: str) -> None:
    config = _alembic_config()
    engine = create_db_engine(database_url)
    try:
        command.upgrade(config, "head")

        with engine.connect() as connection:
            assert set(inspect(connection).get_table_names()) >= PROVENANCE_TABLES
            diff = compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
        assert diff == []

        command.downgrade(config, "base")

        with engine.connect() as connection:
            assert not PROVENANCE_TABLES & set(inspect(connection).get_table_names())
    finally:
        engine.dispose()
