"""Alembic migration environment.

The URL comes from application settings (DATABASE_URL). `render_as_batch` lets ALTER TABLE
work on SQLite while keeping migrations Postgres-compatible.
"""

from logging.config import fileConfig

from sqlalchemy import text
from sqlmodel import SQLModel

from alembic import context
from app.core.config import get_settings
from app.infra.database import create_db_engine
from app.repositories import models  # noqa: F401 - registers the tables on SQLModel.metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata

DATABASE_URL = get_settings().database_url


def run_migrations_offline() -> None:
    """Emit SQL to stdout without connecting (`alembic upgrade head --sql`)."""
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply migrations against the configured database."""
    # Same engine factory as the app, so the SQLite parent directory is created if missing.
    engine = create_db_engine(DATABASE_URL)
    try:
        with engine.connect() as connection:
            if connection.dialect.name == "sqlite":
                # Batch migrations rebuild tables (copy, drop, rename). With foreign keys on, the
                # drop would cascade-delete child rows, so they are off while migrating.
                connection.execute(text("PRAGMA foreign_keys=OFF"))
                connection.commit()
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_as_batch=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
