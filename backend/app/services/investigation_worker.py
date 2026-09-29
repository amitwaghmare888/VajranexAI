"""In-process background worker for investigation runs (see the reliability-jobs skill).

An asyncio queue feeds a fixed pool of tasks started in the FastAPI lifespan. Run state and
every progress event are persisted, so the SSE endpoint can replay them after a page refresh,
and runs left queued or running by a crash are marked failed at the next startup.

A pipeline may hand back a follow-up job (the LLM narrative). It runs after the run has
succeeded, outside the worker pool, and reports on the same event stream as node `narrative`:
"started" is emitted before the run's final event, so a stream knows to wait for it.
"""

import asyncio
import time
from collections import defaultdict
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any, Literal

import structlog
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.orchestrator.contracts import (
    FOLLOW_UP_NODE,
    Emit,
    EventStatus,
    FollowUp,
    Pipeline,
    RunRequest,
)
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import InvestigationEvent

logger = structlog.get_logger(__name__)

RUN_NODE = "run"  # events about the run as a whole
RESTART_ERROR = "Interrupted by a server restart"


def _database_error(exc: SQLAlchemyError) -> str:
    return (
        f"Failed: the database rejected a write ({type(exc).__name__}). "
        "Check that the database is migrated (run just migrate)."
    )


class InvestigationWorker:
    """Runs queued investigations with at most `concurrency` at a time.

    Args:
        engine: Database engine; each run and each event write uses its own session.
        pipeline: What an investigation does.
        concurrency: Worker tasks (runs in parallel).
        run_timeout_seconds: Whole-run deadline; the run fails when it passes.
    """

    def __init__(
        self,
        engine: Engine,
        pipeline: Pipeline,
        *,
        concurrency: int,
        run_timeout_seconds: float,
    ) -> None:
        self._engine = engine
        self._pipeline = pipeline
        self._concurrency = concurrency
        self._run_timeout = run_timeout_seconds
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._tasks: list[asyncio.Task[None]] = []
        self._follow_ups: set[asyncio.Task[None]] = set()
        self._subscribers: dict[str, set[asyncio.Queue[InvestigationEvent]]] = defaultdict(set)

    def recover_orphans(self) -> int:
        """Mark runs left queued or running by a previous process as failed; return how many.

        A database that is not migrated yet is logged and skipped: startup must not fail here
        (readiness reports the database separately).
        """
        try:
            with Session(self._engine) as session:
                repo = InvestigationRepository(session)
                orphans = repo.all_active()
                for run in orphans:
                    repo.set_status(run, "failed", error=RESTART_ERROR)
                    repo.add_event(run, node=RUN_NODE, status="failed", message=RESTART_ERROR)
                for run in repo.pending_narratives():
                    repo.finish_narrative(run, None)
                    repo.add_event(run, node=FOLLOW_UP_NODE, status="failed", message=RESTART_ERROR)
                session.commit()
        except SQLAlchemyError as exc:
            logger.warning("investigation_recovery_skipped", error=type(exc).__name__)
            return 0
        if orphans:
            logger.warning("investigation_orphans_failed", count=len(orphans))
        return len(orphans)

    def start(self) -> None:
        self._tasks = [asyncio.create_task(self._loop()) for _ in range(self._concurrency)]

    async def stop(self) -> None:
        tasks = [*self._tasks, *self._follow_ups]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks = []

    def enqueue(self, run_id: str) -> None:
        self._queue.put_nowait(run_id)

    async def join(self) -> None:
        """Wait until every queued run and its follow-up have finished (tests, scripts)."""
        await self._queue.join()
        while self._follow_ups:
            await asyncio.gather(*self._follow_ups, return_exceptions=True)

    @asynccontextmanager
    async def subscribe(self, run_id: str) -> AsyncIterator[asyncio.Queue[InvestigationEvent]]:
        """Live events of one run, from the moment of subscribing."""
        queue: asyncio.Queue[InvestigationEvent] = asyncio.Queue()
        self._subscribers[run_id].add(queue)
        try:
            yield queue
        finally:
            self._subscribers[run_id].discard(queue)
            if not self._subscribers[run_id]:
                del self._subscribers[run_id]

    def events_after(self, run_id: str, after_seq: int) -> Sequence[InvestigationEvent]:
        with Session(self._engine) as session:
            return InvestigationRepository(session).events_after(run_id, after_seq)

    async def _loop(self) -> None:
        while True:
            run_id = await self._queue.get()
            try:
                await self._execute(run_id)
            except Exception as exc:  # never let one run kill the worker task
                logger.exception(
                    "investigation_worker_error", run_id=run_id, error=type(exc).__name__
                )
            finally:
                self._queue.task_done()

    async def _execute(self, run_id: str) -> None:
        """Run one queued investigation. Once the run is claimed, it always ends succeeded or
        failed: the whole-run deadline covers the first event write too, and any exception
        (a failing event write included) fails the run with a message that says why."""
        request = self._claim(run_id)
        if request is None:
            return
        started = time.monotonic()
        try:
            async with asyncio.timeout(self._run_timeout):
                with Session(self._engine, expire_on_commit=False) as session:
                    self._emit(run_id, RUN_NODE, "started", "Investigation started")
                    report = await self._pipeline.run(session, request, self._emitter(run_id))
        except TimeoutError:
            self._finish(
                run_id, "failed", f"Timed out after {self._run_timeout:.0f} s", None, started
            )
        except SQLAlchemyError as exc:
            logger.exception("investigation_failed", run_id=run_id)
            self._finish(run_id, "failed", _database_error(exc), None, started)
        except Exception as exc:
            logger.exception("investigation_failed", run_id=run_id)
            self._finish(run_id, "failed", f"Failed ({type(exc).__name__})", None, started)
        else:
            follow_up = self._pipeline.follow_up(report)
            if follow_up is not None:
                self._emit(run_id, FOLLOW_UP_NODE, "started", "Writing the narrative")
            self._finish(
                run_id,
                "succeeded",
                "Investigation complete",
                report,
                started,
                narrative_pending=follow_up is not None,
            )
            if follow_up is not None:
                task = asyncio.create_task(self._run_follow_up(request, follow_up))
                self._follow_ups.add(task)
                task.add_done_callback(self._follow_ups.discard)

    def _claim(self, run_id: str) -> RunRequest | None:
        """Mark a queued run running; None when it is gone or no longer queued."""
        with Session(self._engine) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(run_id)
            if run is None or run.status != "queued":
                return None
            request = RunRequest(run.workspace_id, run.case_id, run.id)
            repo.set_status(run, "running")
            session.commit()
            return request

    def _emitter(self, run_id: str) -> Emit:
        async def emit(
            node: str,
            status: EventStatus,
            message: str,
            *,
            duration_ms: int | None = None,
            data: dict[str, Any] | None = None,
        ) -> None:
            self._emit(run_id, node, status, message, duration_ms, data)

        return emit

    async def _run_follow_up(self, request: RunRequest, follow_up: FollowUp) -> None:
        """Run the follow-up with the run deadline; store its report, or keep the template."""
        started = time.monotonic()
        report: dict[str, Any] | None = None
        status: EventStatus = "failed"
        message = "The narrative could not be written; the template narrative stays"
        try:
            async with asyncio.timeout(self._run_timeout):
                with Session(self._engine, expire_on_commit=False) as session:
                    report, message = await follow_up(session, request)
                    session.commit()
            status = "succeeded"
        except Exception:
            logger.exception("narrative_follow_up_failed", run_id=request.run_id)
        with Session(self._engine) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(request.run_id)
            if run is None:
                return
            repo.finish_narrative(run, report)
            session.commit()
        duration_ms = round((time.monotonic() - started) * 1000)
        self._emit(request.run_id, FOLLOW_UP_NODE, status, message, duration_ms)

    def _finish(
        self,
        run_id: str,
        status: Literal["succeeded", "failed"],
        message: str,
        report: dict[str, Any] | None,
        started: float,
        *,
        narrative_pending: bool = False,
    ) -> None:
        with Session(self._engine) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(run_id)
            if run is None or run.status != "running":
                return  # gone, or failed as stalled while this run was still going
            error = None if status == "succeeded" else message
            repo.set_status(run, status, error=error, report=report)
            if narrative_pending:
                run.narrative_status = "pending"
            session.commit()
        duration_ms = round((time.monotonic() - started) * 1000)
        try:
            self._emit(run_id, RUN_NODE, status, message, duration_ms)
        except SQLAlchemyError as exc:
            # The run row already says how it ended; a stream falls back to polling it.
            logger.error(
                "investigation_final_event_failed", run_id=run_id, error=type(exc).__name__
            )

    def _emit(
        self,
        run_id: str,
        node: str,
        status: EventStatus,
        message: str,
        duration_ms: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Persist the event in its own transaction, then hand it to live subscribers."""
        with Session(self._engine, expire_on_commit=False) as session:
            repo = InvestigationRepository(session)
            run = repo.get_any(run_id)
            if run is None:
                return
            event = repo.add_event(
                run,
                node=node,
                status=status,
                message=message,
                duration_ms=duration_ms,
                data=data,
            )
            session.commit()
        for queue in self._subscribers.get(run_id, ()):
            queue.put_nowait(event)
