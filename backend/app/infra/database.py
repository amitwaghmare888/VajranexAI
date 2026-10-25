"""SQL database engine factory and a connectivity probe.

SQLite is used in development; keep SQL Postgres-compatible (no SQLite-only features).
"""

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine


def create_db_engine(database_url: str) -> Engine:
    """Create an engine for `database_url`.

    For file-based SQLite the parent directory is created if missing. Connections are lazy,
    so this never fails because the database is unreachable.
    """
    url = make_url(database_url)
    connect_args: dict[str, object] = {}
    is_sqlite = url.get_backend_name() == "sqlite"
    if is_sqlite:
        # FastAPI runs sync endpoints in a threadpool; allow cross-thread connection reuse.
        connect_args["check_same_thread"] = False
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
    if is_sqlite:
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


def create_scratch_engine() -> Engine:
    """A private in-memory SQLite database with every table, gone once the engine is disposed.

    One shared connection (StaticPool), so every session sees the same database. Foreign keys
    stay off: callers copy in only the rows they need, not every parent row.
    """
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    SQLModel.metadata.create_all(engine)
    return engine


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
    """SQLite ignores foreign keys unless enabled per connection; provenance links rely on them."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class DatabaseProbe:
    """Checks that the database accepts connections and answers a trivial query."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def ping(self) -> str | None:
        """Run `SELECT 1`.

        Returns:
            None when the database is reachable, otherwise a short error description
            (exception class name only, so no connection strings leak).
        """
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            return type(exc).__name__
        return None
