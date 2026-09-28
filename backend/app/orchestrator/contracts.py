"""What the investigation worker needs from a pipeline, and how a pipeline reports progress."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from sqlmodel import Session

EventStatus = Literal["started", "succeeded", "failed", "skipped", "info", "progress"]


class Emit(Protocol):
    """Report progress: node, status, a one-line message for the live timeline (never evidence
    text or identifiers), on a node's final event how long it took in milliseconds (measured
    with a monotonic clock, so the UI never subtracts timestamps), and optional structured
    `data`: `done`/`total` counts on "progress" events, the `stage` on classify_stage's final
    event."""

    def __call__(
        self,
        node: str,
        status: EventStatus,
        message: str,
        *,
        duration_ms: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> Awaitable[None]: ...


@dataclass(frozen=True, slots=True)
class RunRequest:
    workspace_id: str
    case_id: str
    run_id: str


# A slow step that runs after the run has succeeded (the LLM narrative): it returns the
# updated report and a one-line message for the timeline.
FollowUp = Callable[[Session, RunRequest], Awaitable[tuple[dict[str, Any], str]]]
FOLLOW_UP_NODE = "narrative"


class Pipeline(Protocol):
    def follow_up(self, report: dict[str, Any]) -> FollowUp | None:
        """The follow-up job for this report, or None when nothing is pending."""
        ...

    async def run(self, session: Session, request: RunRequest, emit: Emit) -> dict[str, Any]:
        """Investigate the case and return the report (stored on the run).

        Commits its own progress; raises on an unrecoverable failure (the run then fails).
        """
        ...
