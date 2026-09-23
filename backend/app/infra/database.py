"""SQL database engine factory and a connectivity probe.

SQLite is used in development; keep SQL Postgres-compatible (no SQLite-only features).
"""

from pathlib import Path

from sqlalchemy import Engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import create_engine


def create_db_engine(database_url: str) -> Engine:
    """Create an engine for `database_url`.

    For file-based SQLite the parent directory is created if missing. Connections are lazy,
    so this never fails because the database is unreachable.
    """
    url = make_url(database_url)
    connect_args: dict[str, object] = {}
    if url.get_backend_name() == "sqlite":
        # FastAPI runs sync endpoints in a threadpool; allow cross-thread connection reuse.
        connect_args["check_same_thread"] = False
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)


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
