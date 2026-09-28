"""The Alembic migrations build exactly the schema the SQLModel tables describe."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlmodel import SQLModel

from alembic import command
from app.core.config import BACKEND_ROOT, get_settings
from app.infra.database import create_db_engine
from app.repositories import models  # noqa: F401 - registers the tables

PROVENANCE_TABLES = {
    "kg_nodes",
    "kg_edges",
    "investigation_runs",
    "investigation_events",
    "llm_cache",
    "ti_usage",
    "workspaces",
    "users",
    "refresh_tokens",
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


def test_auth_revision_backfills_workspaces_for_existing_rows(database_url: str) -> None:
    """Rows written before workspaces existed get a placeholder workspace, keeping FKs valid."""
    config = _alembic_config()
    engine = create_db_engine(database_url)
    try:
        command.upgrade(config, "281a307874e0")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO cases (id, workspace_id, title, status, created_at) "
                    "VALUES ('case-1', 'legacy-ws', 'Old case', 'open', CURRENT_TIMESTAMP)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO audit_log (id, workspace_id, actor_user_id, action, target_type,"
                    " detail_json, created_at) VALUES ('a-1', 'legacy-ws', 'ghost-user', 'view',"
                    " 'case', '{}', CURRENT_TIMESTAMP)"
                )
            )

        command.upgrade(config, "head")

        with engine.connect() as connection:
            workspaces = connection.execute(text("SELECT id FROM workspaces")).scalars().all()
            actor = connection.execute(text("SELECT actor_user_id FROM audit_log")).scalar_one()
            violations = connection.execute(text("PRAGMA foreign_key_check")).all()
        assert workspaces == ["legacy-ws"]
        assert actor is None
        assert violations == []
    finally:
        engine.dispose()
