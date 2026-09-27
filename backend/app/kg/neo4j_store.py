"""Neo4j graph store: a stub until Sprint 3 (GRAPH_BACKEND=neo4j).

Not required by tests or the demo: `create_graph_store` falls back to the SQLite store and
returns a note that the report lists as a limitation.
"""

from sqlmodel import Session

from app.core.config import Settings
from app.kg.sqlite_store import SqliteGraphStore
from app.kg.store import GraphStore

NEO4J_FALLBACK_NOTE = (
    "GRAPH_BACKEND=neo4j is not implemented yet; the SQLite graph store was used instead."
)


class Neo4jGraphStore:
    """Placeholder for the Sprint 3 backend (neo4j driver, MERGE on `key`, UNWIND batches)."""

    def __init__(self, settings: Settings) -> None:
        raise NotImplementedError(NEO4J_FALLBACK_NOTE)


def create_graph_store(settings: Settings, session: Session) -> tuple[GraphStore, str | None]:
    """The store for this run, plus a limitation note when the configured one is unavailable."""
    if settings.graph_backend == "neo4j":
        return SqliteGraphStore(session), NEO4J_FALLBACK_NOTE
    return SqliteGraphStore(session), None
