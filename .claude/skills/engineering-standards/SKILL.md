---
name: engineering-standards
description: Use for ANY code change in VAJRANEX. Defines the professional code structure, layering, naming, typing, error handling, logging, testing, git and CI conventions a senior full-stack team would follow. Read before writing code in backend/ or frontend/.
---

# Engineering Standards

## Tooling
- Python 3.11, dependency management with `uv` (pyproject.toml + uv.lock). Lint/format: ruff. Types: mypy --strict on app/. Tests: pytest, pytest-asyncio, coverage >= 75 percent on domain modules.
- Frontend: pnpm, React 19, Vite, TypeScript strict (`noUncheckedIndexedAccess` on), ESLint (typescript-eslint strict), Prettier, Vitest + Testing Library, Playwright for 3 end-to-end flows.
- pre-commit runs ruff, mypy, eslint, prettier, and a secret scanner on every commit.
- Import boundaries enforced with import-linter (backend) and eslint-plugin-boundaries (frontend).

## Backend layering (strict dependency direction)
```
api/v1 (routers)  ->  services (use cases)  ->  domain modules + repositories + infra clients
```
```
backend/
  pyproject.toml  alembic.ini  alembic/versions/
  app/
    main.py                 # create_app() factory, lifespan loads models and clients
    core/                   # config (pydantic-settings), logging (structlog), errors, security, schemas, hashing, normalize
    api/deps.py             # dependency providers (db session, services, current user)
    api/v1/routers/         # cases.py, evidence.py, investigations.py, graph.py, claims.py, reports.py, quick_check.py, auth.py, health.py
    api/v1/dto/             # request/response models (never expose DB models directly)
    services/               # case_service, evidence_service, investigation_service, report_service, auth_service
    repositories/           # SQLModel repositories: cases, evidence, tool_runs, artifacts, claims, users
    infra/                  # llm (OmniRoute), threat_intel/*, cache, neo4j driver, storage
    agents/ tools/ ml/ decide/ kg/ orchestrator/ corroboration/ stages/ report/   # domain modules
  tests/unit/  tests/integration/  tests/fixtures/  tests/golden/
```
Rules:
1. Routers are thin: validate DTO, call one service method, map result to DTO. No business logic, no DB queries in routers.
2. Domain modules (agents, corroboration, stages, kg, decide, report) never import FastAPI, routers or DTOs.
3. External systems (LLM, Laya, threat intel, Neo4j, filesystem) live behind small interfaces in infra/ so tests use fakes.
4. Constructor injection only; no module-level singletons except settings and logger. Wire dependencies in `api/deps.py`.
5. Database changes only through Alembic migrations. SQLite for dev, Postgres-compatible SQL (no SQLite-only features).
6. All endpoints under `/api/v1`, typed responses, pagination `?limit&cursor` on lists.

## Errors and logging
- Domain exceptions in `core/errors.py` (NotFound, ValidationFailed, ExternalServiceUnavailable, QuotaExceeded). One exception handler maps them to RFC 9457 problem+json with a stable `code`.
- Never swallow exceptions silently. External failures degrade gracefully and are recorded on the tool_run.
- structlog JSON logs with `request_id`, `case_id`, `tool_run_id`. No secrets or raw evidence text in logs.

## Frontend structure (feature-sliced)
```
frontend/src/
  app/          # router, providers (QueryClient, theme, auth), error boundary, layout shell
  pages/        # route components only compose features
  features/     # cases, evidence, investigation, graph, claims, report, quick-check, auth, settings, landing
    <feature>/  api.ts (TanStack Query hooks) components/ hooks/ types.ts index.ts (public API)
  shared/       # ui (shadcn components), lib (utils, format), api (generated OpenAPI client + fetcher), config
```
Rules: features import only from `shared` and other features' `index.ts`; API types generated from OpenAPI (`pnpm gen:api`), never hand-written; forms with react-hook-form + zod; no `any`; components under 200 lines; state: server state in TanStack Query, UI state local, global only for auth/theme.

## Code quality rules (both sides)
- Files under 300 lines, functions under 40 lines where practical; split by responsibility.
- Names: Python snake_case modules/functions, PascalCase classes; TS camelCase, PascalCase components, kebab-case files except components.
- Public functions have docstrings/TSDoc stating inputs, outputs and failure behavior.
- No magic numbers: thresholds and weights live in YAML config with comments.
- Every bug fix adds a failing test first.

## Git and delivery
- Trunk-based: short-lived branches `feat/`, `fix/`, `chore/`, `docs/`; Conventional Commits; squash merge via PR with one reviewer.
- PR template checklist must be complete. CI must be green before merge.
- Architecture decisions recorded as ADRs in docs/adr (one page each).
- `make dev`, `make test`, `make lint`, `make fmt`, `make migrate`, `make seed`, `make eval` are the only entry points documented in README.
