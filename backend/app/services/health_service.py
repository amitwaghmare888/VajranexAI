"""Liveness and readiness use cases."""

from dataclasses import dataclass, field
from typing import Literal, Protocol

CheckStatus = Literal["ok", "fail"]


class DatabasePinger(Protocol):
    """Anything that can report database reachability (see `app.infra.database.DatabaseProbe`)."""

    def ping(self) -> str | None:
        """Return None when healthy, otherwise a short error description."""
        ...


@dataclass(frozen=True, slots=True)
class ComponentCheck:
    """Outcome of one readiness check."""

    status: CheckStatus
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    """Aggregated readiness: ready only when every component check passed."""

    checks: dict[str, ComponentCheck] = field(default_factory=dict)

    @property
    def is_ready(self) -> bool:
        """True when all checks report `ok`."""
        return all(check.status == "ok" for check in self.checks.values())


class HealthService:
    """Answers "is the process alive" and "can it serve traffic"."""

    def __init__(self, database: DatabasePinger) -> None:
        self._database = database

    def is_alive(self) -> bool:
        """Liveness never touches dependencies: reaching this code means the process is up."""
        return True

    def readiness(self) -> ReadinessReport:
        """Check every dependency the API needs to serve requests.

        Neo4j, the decision model and OmniRoute join this list in later sprints; the app must
        stay usable offline, so optional dependencies will report without failing readiness.
        """
        db_error = self._database.ping()
        database = (
            ComponentCheck(status="ok")
            if db_error is None
            else ComponentCheck(status="fail", detail=db_error)
        )
        return ReadinessReport(checks={"database": database})
