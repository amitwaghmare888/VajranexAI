---
description: Always-on project rules for VAJRANEX AI. Apply to every task in this workspace.
---

# VAJRANEX AI: Core Rules

Project: "VAJRANEX AI: A Multi-Agent Knowledge Graph Framework for Early Detection and Prediction of Multi-Stage Cyber Fraud". Major project, Dept. of Computer Engineering, Saraswati College of Engineering, Kharghar.

## Golden pipeline (never break this flow)
Evidence ingestion -> Specialized agents -> Entity/relation extraction -> Knowledge Graph -> Corroboration (claims) -> Fraud stage -> Next-stage prediction -> Explainable report.

## Hard rules
1. Read `docs/ARCHITECTURE.md`, the `engineering-standards` skill and the relevant feature skill before changing any module.
2. All agent outputs MUST be the `AgentFinding` Pydantic model in `backend/app/core/schemas.py`. Never return free-form dicts between modules.
3. Every tool call that touches evidence MUST write a `tool_runs` row and link its outputs as `artifacts` with the SHA-256 of the input evidence. No untraceable conclusions.
4. LLMs extract, classify and explain. They do NOT invent evidence. Every claim must cite artifact IDs that exist in the provenance DB.
5. Code under `legacy_kavach/` is a read-only reference. Port logic into `backend/app/tools/` with an attribution header; never edit the legacy folder.
6. Secrets only in `.env` (never commit). Use `backend/app/core/config.py` for settings.
7. No real personal data in `data/`. Use public datasets or synthetic cases only.
8. Work in small, verifiable steps: plan, implement one module, run `/verify`, then continue.
9. Prefer simple, deterministic code over clever abstractions. This is a 6-week prototype with a live demo at the end.
10. Do not claim novelty in code comments or docs ("first ever", "no one has done"). Describe what the system does.

11. The app must fully work with ZERO API keys (offline mode). Missing keys degrade features, they never break the pipeline.
14. The decision layer (open-source Laya by default, TypeSafe Jev optional) is one signal family. It can never confirm a claim on its own, and evidence text sent to it is treated as adversarial.
13. Every frontend change follows the `premium-saas-ui` skill checklist (loading, empty, error, success states).
12. Cache every external call (LLM and threat intel) in SQLite keyed by input hash. Free quotas are the scarcest resource.

## Stack (fixed unless the team decides otherwise)
- Backend: Python 3.11, FastAPI, Pydantic v2, SQLModel (SQLite provenance), LangGraph (orchestration), neo4j Python driver.
- LLM: all calls go through OmniRoute (self-hosted, OpenAI-compatible, http://localhost:20128/v1) via `backend/app/core/llm.py`. Never call a provider SDK directly. See skill `free-tier-llm`.
- Local-first: identifiers, URL/text/audio classification and OCR run locally without any API key. External APIs only enrich. See skills `local-models` and `evidence-ingestion`.
- Knowledge Graph: Neo4j 5 Community (Docker) or AuraDB Free.
- Frontend: React 19 + Vite + TypeScript + Tailwind, Cytoscape.js for graphs, TanStack Query, SSE for live progress.
- Decision model: Laya (laya-multilingual) behind the Jev-compatible DecisionBackend interface.
- Tooling: uv, ruff, mypy, pytest, import-linter; pnpm, eslint, prettier, vitest, playwright. See `engineering-standards`.
