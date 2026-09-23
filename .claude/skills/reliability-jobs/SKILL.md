---
name: reliability-jobs
description: Use when implementing investigation runs as background jobs, retries, timeouts, health checks, SSE progress, startup/shutdown, or anything that affects whether VAJRANEX runs smoothly under demo conditions.
---

# Reliability and Background Jobs

## Investigation jobs
- `POST /api/v1/cases/{id}/investigations` creates an `investigation_runs` row (queued) and returns 202 with run id. Work happens in a background worker, never inside the request.
- Worker: in-process asyncio queue with a fixed pool (2 concurrent runs) started in the FastAPI lifespan. Job state persisted in the DB (queued, running, succeeded, failed, cancelled) with per-node progress, so a restart marks orphaned runs failed and the UI shows a retry button.
- Idempotent: re-running a case reuses cached tool results (hash keys) and MERGE graph writes; a run never duplicates claims (claims are replaced per run, old runs kept for history).
- SSE endpoint `/api/v1/investigations/{run_id}/events` replays stored events first, then streams live ones, so refreshing the page never loses progress.

## Timeouts and degradation
- Per external call timeout (LLM 30 s, threat intel 8 s, decision model 10 s), per agent timeout 60 s, whole run timeout 5 min.
- Circuit breaker per external source: after 3 consecutive failures skip that source for 5 minutes and mark `unknown`.
- A failed agent never fails the run; the report lists it under limitations.

## Health
- `/health/live` (process up) and `/health/ready` (DB, graph store, decision model loaded, OmniRoute reachable, each TI source status). Settings/Health page reads `/health/ready`.
- Warm-up on startup: load models, run one dummy decision, verify DB migrations are current; refuse to report ready until done.

## Performance targets
Golden case end to end under 45 s with fixtures, under 90 s live; UI interactions under 100 ms; graph up to 300 nodes renders smoothly (use cose-bilkent layout, collapse low-degree leaves above that).
