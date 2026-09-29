"""Worker behaviour without HTTP: live events, run timeout, orphan recovery, node timeout."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, SQLModel

from app.infra.database import create_db_engine
from app.orchestrator.contracts import Emit, FollowUp, RunRequest
from app.orchestrator.pipeline import InvestigationPipeline, NodeSpec, RunState
from app.orchestrator.provenance import Provenance
from app.repositories.cases import CaseRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import InvestigationEvent
from app.repositories.workspaces import WorkspaceRepository
from app.services.investigation_worker import RESTART_ERROR, InvestigationWorker


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'w.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _queued_run(engine: Engine, status: str = "queued") -> str:
    with Session(engine) as session:
        workspace = WorkspaceRepository(session).create(name="WS")
        case = CaseRepository(session).create(workspace_id=workspace.id, title="Case")
        run = InvestigationRepository(session).create(
            workspace_id=workspace.id, case_id=case.id, requested_by=None
        )
        run.status = status
        session.commit()
        return run.id


class SlowPipeline:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds

    def follow_up(self, report: dict[str, Any]) -> FollowUp | None:
        return None

    async def run(self, session: Session, request: RunRequest, emit: Emit) -> dict[str, Any]:
        await emit("agents", "started", "Analysing")
        await asyncio.sleep(self.seconds)
        return {}


def _status(engine: Engine, run_id: str) -> tuple[str, str | None]:
    with Session(engine) as session:
        run = InvestigationRepository(session).get_any(run_id)
        assert run is not None
        return run.status, run.error


async def test_subscribers_receive_live_events_until_the_end(engine: Engine) -> None:
    worker = InvestigationWorker(engine, SlowPipeline(0.01), concurrency=2, run_timeout_seconds=5)
    run_id = _queued_run(engine)
    received: list[InvestigationEvent] = []
    worker.start()
    async with worker.subscribe(run_id) as live:
        worker.enqueue(run_id)
        while not received or received[-1].node != "run" or received[-1].status == "started":
            received.append(await asyncio.wait_for(live.get(), 5))
    await worker.stop()

    assert [(e.node, e.status) for e in received] == [
        ("run", "started"),
        ("agents", "started"),
        ("run", "succeeded"),
    ]


async def test_whole_run_timeout_fails_the_run(engine: Engine) -> None:
    worker = InvestigationWorker(engine, SlowPipeline(5), concurrency=1, run_timeout_seconds=0.1)
    run_id = _queued_run(engine)
    worker.start()
    worker.enqueue(run_id)
    await asyncio.wait_for(worker.join(), 5)
    await worker.stop()

    assert _status(engine, run_id) == ("failed", "Timed out after 0 s")


def test_restart_marks_orphaned_runs_failed(engine: Engine) -> None:
    running = _queued_run(engine, status="running")
    queued = _queued_run(engine)
    worker = InvestigationWorker(engine, SlowPipeline(0), concurrency=1, run_timeout_seconds=1)

    assert worker.recover_orphans() == 2
    assert _status(engine, running) == ("failed", RESTART_ERROR)
    assert _status(engine, queued) == ("failed", RESTART_ERROR)
    assert worker.events_after(running, 0)[-1].message == RESTART_ERROR


async def test_a_node_past_its_deadline_fails_with_a_timeout_event(engine: Engine) -> None:
    async def slow(session: Session, state: RunState, prov: Provenance) -> str:
        await asyncio.sleep(5)
        return "never"

    pipeline = InvestigationPipeline(
        [NodeSpec("agents", "Analysing", slow)], node_timeout_seconds=0.05
    )
    events: list[tuple[str, str, str]] = []
    durations: list[int | None] = []

    async def emit(
        node: str, status: str, message: str, *, duration_ms: int | None = None, **_: object
    ) -> None:
        events.append((node, status, message))
        durations.append(duration_ms)

    with Session(engine) as session, pytest.raises(TimeoutError):
        await pipeline.run(session, RunRequest("ws", "case", "run"), emit)  # type: ignore[arg-type]

    assert events == [
        ("agents", "started", "Analysing"),
        ("agents", "failed", "Timed out after 0 s"),
    ]
    assert durations[0] is None
    assert durations[1] is not None
    assert 40 <= durations[1] < 5000


class NarratingPipeline:
    """Succeeds at once and hands back a narrative follow-up (or a failing one)."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    def follow_up(self, report: dict[str, Any]) -> FollowUp | None:
        async def narrate(session: Session, request: RunRequest) -> tuple[dict[str, Any], str]:
            await asyncio.sleep(0.01)
            if self.fail:
                raise RuntimeError("gateway down")
            return {
                **report,
                "narrative": "LLM text",
                "narrative_pending": False,
            }, "Narrative written"

        return narrate if report.get("narrative_pending") else None

    async def run(self, session: Session, request: RunRequest, emit: Emit) -> dict[str, Any]:
        return {"narrative": "Template", "narrative_pending": True}


def _run_row(engine: Engine, run_id: str) -> tuple[str | None, dict[str, Any]]:
    with Session(engine) as session:
        run = InvestigationRepository(session).get_any(run_id)
        assert run is not None
        return run.narrative_status, run.report_json


async def test_the_narrative_follows_the_succeeded_run_on_the_same_stream(engine: Engine) -> None:
    worker = InvestigationWorker(engine, NarratingPipeline(), concurrency=1, run_timeout_seconds=5)
    run_id = _queued_run(engine)
    worker.start()
    worker.enqueue(run_id)
    await worker.join()
    await worker.stop()

    events = [(e.node, e.status) for e in worker.events_after(run_id, 0)]
    assert events == [
        ("run", "started"),
        ("narrative", "started"),  # before the run's final event, so streams wait for it
        ("run", "succeeded"),
        ("narrative", "succeeded"),
    ]
    assert worker.events_after(run_id, 0)[-1].duration_ms is not None
    assert _run_row(engine, run_id) == (
        "done",
        {"narrative": "LLM text", "narrative_pending": False},
    )


async def test_a_failed_narrative_keeps_the_template_and_clears_pending(engine: Engine) -> None:
    worker = InvestigationWorker(
        engine, NarratingPipeline(fail=True), concurrency=1, run_timeout_seconds=5
    )
    run_id = _queued_run(engine)
    worker.start()
    worker.enqueue(run_id)
    await worker.join()
    await worker.stop()

    assert _status(engine, run_id) == ("succeeded", None)
    assert worker.events_after(run_id, 0)[-1].node == "narrative"
    assert worker.events_after(run_id, 0)[-1].status == "failed"
    assert _run_row(engine, run_id) == (
        "failed",
        {"narrative": "Template", "narrative_pending": False},
    )


async def test_a_narrative_interrupted_by_a_restart_is_marked_failed(engine: Engine) -> None:
    run_id = _queued_run(engine)
    with Session(engine) as session:
        repo = InvestigationRepository(session)
        run = repo.get_any(run_id)
        assert run is not None
        repo.set_status(run, "succeeded", report={"narrative_pending": True})
        run.narrative_status = "pending"
        session.commit()

    InvestigationWorker(
        engine, NarratingPipeline(), concurrency=1, run_timeout_seconds=5
    ).recover_orphans()

    assert _run_row(engine, run_id) == ("failed", {"narrative_pending": False})


def _failing_event_writes(monkeypatch: pytest.MonkeyPatch, *, node: str | None) -> None:
    """Make event writes raise like an unmigrated table (only for `node`, or all when None)."""
    original = InvestigationRepository.add_event

    def add_event(self: InvestigationRepository, run: Any, **kwargs: Any) -> InvestigationEvent:
        if node is None or kwargs["node"] == node:
            raise OperationalError("INSERT", {}, Exception("no such table: investigation_events"))
        return original(self, run, **kwargs)

    monkeypatch.setattr(InvestigationRepository, "add_event", add_event)


async def test_a_failing_event_write_fails_the_run_instead_of_hanging(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _failing_event_writes(monkeypatch, node=None)
    worker = InvestigationWorker(engine, SlowPipeline(0), concurrency=1, run_timeout_seconds=5)
    run_id = _queued_run(engine)
    worker.start()
    worker.enqueue(run_id)
    await asyncio.wait_for(worker.join(), 5)
    await worker.stop()

    status, error = _status(engine, run_id)
    assert status == "failed"
    assert error is not None
    assert "database" in error
    assert "just migrate" in error


async def test_a_failing_node_event_write_fails_the_run_with_a_final_event(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _failing_event_writes(monkeypatch, node="agents")
    worker = InvestigationWorker(engine, SlowPipeline(0), concurrency=1, run_timeout_seconds=5)
    run_id = _queued_run(engine)
    worker.start()
    worker.enqueue(run_id)
    await asyncio.wait_for(worker.join(), 5)
    await worker.stop()

    assert _status(engine, run_id)[0] == "failed"
    final = worker.events_after(run_id, 0)[-1]
    assert (final.node, final.status) == ("run", "failed")
