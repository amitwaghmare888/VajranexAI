# ADR 0003: A plain async pipeline for investigations, LangGraph later if needed

Status: accepted
Date: 2026-09-27

## Context
An investigation runs a fixed chain: ingest, specialist agents, knowledge-graph write, corroboration, stage classification, next-stage prediction and report. The skills name LangGraph for orchestration.

For Sprint 1 the requirements are:
- one text agent;
- one node after another, with no branching or loops;
- per-node progress events and deadlines;
- provenance records for every step;
- runs that survive a page refresh (a background worker with persisted events);
- runs on an 8 GB laptop, offline.

## Decision
`app/orchestrator/pipeline.py` is a plain async sequence of explicit nodes:

    ingest -> agents -> kg_write -> corroborate -> classify_stage -> predict_next -> build_report

- **Nodes.** Each node is an async function `(session, state, provenance) -> message`, with a name and a timeline label (`NodeSpec`).
- **Runner.** `InvestigationPipeline` emits `started`, `succeeded` or `failed` around each node, enforces a per-node deadline (`INVESTIGATION_NODE_TIMEOUT_SECONDS`) and commits after every node.
- **Assembly.** `orchestrator/build.py` builds the node list and binds each node's dependencies (LLM client, decision service, graph store).
- **Background work.** The worker (`services/investigation_worker.py`) runs pipelines in the background under a whole-run deadline and persists every event for SSE replay.

## Alternatives considered
- **LangGraph StateGraph now.** It adds a dependency and a second state model, and its value (conditional edges, parallel fan-out, checkpointing) is not needed yet. Our own persisted events already cover checkpoint-style replay for the UI.
- **Celery or RQ with Redis.** These add a broker process, which costs memory and setup on student laptops. The reliability-jobs skill specifies an in-process asyncio worker.

## Consequences
- The flow is easy to read, test (each node is a function) and explain in the viva.
- Nodes run one after another. Parallel fan-out over evidence kinds (Sprint 2) can be done inside the `agents` node with `asyncio.gather`, or by moving to LangGraph.
- **Moving to LangGraph later** is mechanical: each `NodeSpec.run` becomes a graph node over the same `RunState`, and `emit` becomes a callback. The event, provenance and worker contracts do not change.
- **SQLite allows one writer.** Nodes must commit before awaiting slow external calls (LLM, decision model), so two concurrent runs never block each other.
