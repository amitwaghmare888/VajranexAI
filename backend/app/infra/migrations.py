"""Is the database at the Alembic head? A database behind the code fails in odd places (a run
whose first event write fails), so readiness and starting an investigation check this first."""

from pathlib import Path

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

ALEMBIC_DIR = Path(__file__).resolve().parents[2] / "alembic"
NOT_MIGRATED = "Database not migrated: run just migrate"


def head_revisions() -> frozenset[str]:
    """The head revision(s) of the migration scripts shipped with this code."""
    return frozenset(ScriptDirectory(str(ALEMBIC_DIR)).get_heads())


class MigrationCheck:
    """Compares the database's Alembic revision with the code's head.

    Once the database is found current the answer is remembered (migrations never go backwards
    under a running server); until then every call re-reads the revision, so running
    `just migrate` fixes a running server without a restart.
    """

    def __init__(self, engine: Engine, heads: frozenset[str] | None = None) -> None:
        self._engine = engine
        self._heads = heads if heads is not None else head_revisions()
        self._current = False

    def problem(self) -> str | None:
        """None when the database is at head, otherwise `NOT_MIGRATED`."""
        if self._current:
            return None
        try:
            with self._engine.connect() as connection:
                revisions = frozenset(MigrationContext.configure(connection).get_current_heads())
        except SQLAlchemyError:
            return NOT_MIGRATED
        self._current = revisions == self._heads
        return None if self._current else NOT_MIGRATED
