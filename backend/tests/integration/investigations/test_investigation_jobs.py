"""Investigation jobs over the API with a fake pipeline: 202, status, events, SSE replay."""

import asyncio
import json
import time
from datetime import timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from sqlmodel import Session

from app.core.config import Settings
from app.infra.migrations import MigrationCheck
from app.main import create_app
from app.orchestrator.contracts import Emit, FollowUp, RunRequest
from app.repositories.investigations import InvestigationRepository
from app.repositories.models import Case, utcnow
from tests.conftest import FakeClock
from tests.integration.conftest import ApiClient, UserFactory


class FakePipeline:
    def __init__(self) -> None:
        self.fail = False
        self.delay = 0.0
        self.narrate = False
        self.detailed = False
        self.requests: list[RunRequest] = []

    def follow_up(self, report: dict[str, Any]) -> FollowUp | None:
        async def narrate(session: Session, request: RunRequest) -> tuple[dict[str, Any], str]:
            await asyncio.sleep(0.2)
            return {**report, "narrative_pending": False}, "Narrative written"

        return narrate if self.narrate else None

    async def run(self, session: Session, request: RunRequest, emit: Emit) -> dict[str, Any]:
        self.requests.append(request)
        await emit("ingest", "started", "Verifying")
        await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("boom")
        await emit("ingest", "succeeded", "Verified 1 evidence item", duration_ms=1234)
        if self.detailed:
            await emit("agents", "progress", "Scanning text", data={"done": 0, "total": 2})
            await emit("agents", "progress", "LLM extraction")
            stage = {"current": "S3_PHISHING_DELIVERY", "reached": ["S1_INITIAL_CONTACT"]}
            await emit("classify_stage", "succeeded", "Current stage", data={"stage": stage})
        return {"risk_level": "HIGH"}


@pytest.fixture
def pipeline() -> FakePipeline:
    return FakePipeline()


@pytest.fixture
def app(settings: Settings, clock: FakeClock, pipeline: FakePipeline) -> FastAPI:
    return create_app(settings, clock=clock, pipeline=pipeline)


def _case_with_evidence(api: ApiClient, make_user: UserFactory) -> str:
    make_user("asha@example.com")
    api.login("asha@example.com")
    case_id: str = api.post("/api/v1/cases", {"title": "Job offer"}).json()["id"]
    api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "Pay the fee now"})
    return case_id


def _wait(api: ApiClient, run_id: str, timeout: float = 5.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run: dict[str, Any] = api.get(f"/api/v1/investigations/{run_id}").json()
        if run["status"] in ("succeeded", "failed"):
            return run
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def _sse(api: ApiClient, run_id: str, last_id: int | None = None) -> list[dict[str, Any]]:
    headers = {"Last-Event-ID": str(last_id)} if last_id is not None else {}
    with api.http.stream(
        "GET", f"/api/v1/investigations/{run_id}/events", headers=headers
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join(response.iter_text())
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def test_run_is_queued_executed_and_its_events_replayed(
    api: ApiClient, make_user: UserFactory, pipeline: FakePipeline
) -> None:
    case_id = _case_with_evidence(api, make_user)

    started = api.post(f"/api/v1/cases/{case_id}/investigations")

    assert started.status_code == 202
    run_id = started.json()["id"]
    assert _wait(api, run_id)["status"] == "succeeded"
    assert pipeline.requests[0].case_id == case_id
    events = _sse(api, run_id)
    assert [(e["node"], e["status"]) for e in events] == [
        ("run", "started"),
        ("ingest", "started"),
        ("ingest", "succeeded"),
        ("run", "succeeded"),
    ]
    assert [e["seq"] for e in events] == [1, 2, 3, 4]
    # Durations are explicit milliseconds on final events; timestamps always carry UTC.
    assert [e["duration_ms"] for e in events[:3]] == [None, None, 1234]
    assert isinstance(events[3]["duration_ms"], int)
    assert all(e["created_at"].endswith(("Z", "+00:00")) for e in events)
    assert [e["seq"] for e in _sse(api, run_id, last_id=2)] == [3, 4]
    assert [r["id"] for r in api.get(f"/api/v1/cases/{case_id}/investigations").json()] == [run_id]


def test_progress_counts_and_the_stage_are_stored_and_replayed(
    api: ApiClient, make_user: UserFactory, pipeline: FakePipeline
) -> None:
    pipeline.detailed = True
    case_id = _case_with_evidence(api, make_user)
    run_id = api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"]
    _wait(api, run_id)

    events = {(e["node"], e["message"]): e for e in _sse(api, run_id)}

    scanning = events[("agents", "Scanning text")]
    assert (scanning["status"], scanning["done"], scanning["total"]) == ("progress", 0, 2)
    llm = events[("agents", "LLM extraction")]
    assert (llm["done"], llm["total"], llm["stage"]) == (None, None, None)
    assert events[("classify_stage", "Current stage")]["stage"] == {
        "current": "S3_PHISHING_DELIVERY",
        "reached": ["S1_INITIAL_CONTACT"],
    }


def test_a_second_start_while_running_returns_the_same_run(
    api: ApiClient, make_user: UserFactory, pipeline: FakePipeline
) -> None:
    pipeline.delay = 0.5
    case_id = _case_with_evidence(api, make_user)

    first = api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"]
    second = api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"]

    assert first == second
    _wait(api, first)


def test_a_failing_pipeline_fails_the_run(
    api: ApiClient, make_user: UserFactory, pipeline: FakePipeline
) -> None:
    pipeline.fail = True
    case_id = _case_with_evidence(api, make_user)

    run = _wait(api, api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"])

    assert run["status"] == "failed"
    assert run["error"] == "Failed (RuntimeError)"
    assert _sse(api, run["id"])[-1]["status"] == "failed"


def test_start_is_refused_with_503_while_the_database_is_not_migrated(
    app: FastAPI, api: ApiClient, make_user: UserFactory, pipeline: FakePipeline
) -> None:
    case_id = _case_with_evidence(api, make_user)
    app.state.migrations = MigrationCheck(app.state.engine, heads=frozenset({"a_newer_head"}))

    response = api.post(f"/api/v1/cases/{case_id}/investigations")

    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "database_not_migrated"
    assert body["detail"] == "Database not migrated: run just migrate"
    assert pipeline.requests == []


def _running_run(db: Session, case_id: str, *, quiet_for: timedelta) -> str:
    case = db.get(Case, case_id)
    assert case is not None
    repo = InvestigationRepository(db)
    run = repo.create(workspace_id=case.workspace_id, case_id=case_id, requested_by=None)
    repo.set_status(run, "running")
    event = repo.add_event(run, node="run", status="started", message="Investigation started")
    run.started_at = event.created_at = utcnow() - quiet_for
    db.commit()
    return run.id


def test_retry_fails_a_stalled_run_and_queues_a_new_one(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case_with_evidence(api, make_user)
    stalled = _running_run(db, case_id, quiet_for=timedelta(seconds=61))

    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()

    assert run["id"] != stalled
    old = api.get(f"/api/v1/investigations/{stalled}").json()
    assert old["status"] == "failed"
    assert old["error"] == "Stalled: no progress for 60 s; retried"
    assert _wait(api, run["id"])["status"] == "succeeded"


def test_a_running_run_with_recent_progress_is_returned_as_it_is(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case_with_evidence(api, make_user)
    busy = _running_run(db, case_id, quiet_for=timedelta(seconds=5))

    assert api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"] == busy


def test_start_needs_evidence_a_writer_and_the_callers_workspace(
    api: ApiClient, make_user: UserFactory
) -> None:
    owner = make_user("owner@example.com")
    make_user("viewer@example.com", role="viewer", workspace_id=owner.workspace_id)
    api.login("owner@example.com")
    empty = api.post("/api/v1/cases", {"title": "Empty"}).json()["id"]

    assert api.post(f"/api/v1/cases/{empty}/investigations").status_code == 422

    api.post("/api/v1/auth/logout")
    api.login("viewer@example.com")
    assert api.post(f"/api/v1/cases/{empty}/investigations").status_code == 403

    api.post("/api/v1/auth/logout")
    make_user("other@example.com")
    api.login("other@example.com")
    assert api.post(f"/api/v1/cases/{empty}/investigations").status_code == 404
    assert api.get("/api/v1/investigations/unknown").status_code == 404


def test_the_stream_stays_open_until_the_narrative_arrives(
    api: ApiClient, make_user: UserFactory, pipeline: FakePipeline
) -> None:
    pipeline.narrate = True
    case_id = _case_with_evidence(api, make_user)
    run_id = api.post(f"/api/v1/cases/{case_id}/investigations").json()["id"]

    events = _sse(api, run_id)  # connects while the run or its narrative is still going

    assert [(e["node"], e["status"]) for e in events][-3:] == [
        ("narrative", "started"),
        ("run", "succeeded"),
        ("narrative", "succeeded"),
    ]
    # A reconnect after the run's final event still waits for (and ends at) the narrative.
    assert [e["node"] for e in _sse(api, run_id, last_id=5)] == ["narrative"]
