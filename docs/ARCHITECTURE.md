# VAJRANEX AI: Architecture

Status: Sprint 0 scaffold. Modules exist as empty packages; this page grows as they are implemented.

## Golden pipeline
Evidence ingestion -> specialist agents -> entity/relation extraction -> knowledge graph -> corroboration (claims) -> fraud stage -> next-stage prediction -> explainable report.

## Backend (`backend/app`)
Strict dependency direction, enforced by import-linter (`uv run lint-imports`, contracts in `backend/pyproject.toml`):

```
main (create_app)
  -> api            routers, DTOs, deps.py (wiring), middleware, problem+json handlers
    -> services     use cases; one service method per router call
      -> repositories | infra | agents | tools | ml | decide | kg | orchestrator | corroboration | stages | report
        -> core     config, logging, errors (no web framework imports)
```

| Package | Responsibility |
|---|---|
| `core/` | `Settings` (pydantic-settings, repo-root `.env`), structlog setup, domain errors (`AppError` and subclasses with stable `code`), `schemas.py` (`AgentFinding` and the shared contracts/literals), `hashing.py` (streaming SHA-256 of evidence bytes), `normalize.py` (E.164 phones with default region IN, lowercase emails, canonical URLs, registered domain from tldextract's bundled suffix list, fully offline) |
| `api/` | Thin routers. `/health/*` (unversioned, outside OpenAPI) and `/api/v1/*`. Every error is RFC 9457 `application/problem+json` with `code` and `request_id` |
| `services/` | Use cases. Depend on small protocols, wired in `api/deps.py` |
| `repositories/` | SQLModel provenance tables in `models.py` (`cases`, `evidence`, `tool_runs`, `artifacts`, `claims`, `claim_support`, `anomalies`, `audit_log`) and one repository per table. Every workspace-owned row has `workspace_id`; reads from another workspace behave like missing rows. Artifacts carry the SHA-256 of the evidence their tool run read; a claim must cite at least one artifact of its own case. Repositories flush, services commit. SQLite foreign keys are enabled per connection (disabled only while migrating) |
| `tools/pii_mask.py` | Reversible masking before LLM prompts: `<PHONE_n>`, `<EMAIL_n>`, `<UPI_n>`, `<ACCOUNT_n>`, `<CARD_n>` (Luhn), `<AADHAAR_n>`; works on English, Hinglish and Hindi text; `unmask(mask(t)) == t` |
| `infra/` | Adapters for external systems: database engine/probe today; Neo4j, OmniRoute LLM, threat intel, storage later |
| domain modules | `agents`, `tools`, `ml`, `decide`, `kg`, `orchestrator`, `corroboration`, `stages`, `report` (see the vajranex-architecture skill) |

Contracts:
1. Layers: lower layers never import higher ones.
2. Only `api` (and `main`) may import `fastapi`/`starlette`.
3. Routers never import `repositories` or `infra` directly; they receive services via `api/deps.py`.

Health: `GET /health/live` (process up, no dependency checks) and `GET /health/ready` (200 when all checks pass, 503 with per-check detail otherwise). Readiness currently checks the SQL database; Neo4j, the decision model and OmniRoute are added in their sprints and must not break offline mode.

Migrations: Alembic (`backend/alembic`), URL taken from `Settings`, `render_as_batch=True` for SQLite, deterministic constraint names via a naming convention. `tests/integration/test_migrations.py` checks that `upgrade head` matches the models exactly.

## Frontend (`frontend/src`)
Feature-sliced, enforced by `eslint-plugin-boundaries` (`frontend/eslint.config.js`):

| Layer | May import |
|---|---|
| `app/` (router, providers, layout shell, error boundary) | pages, features (public `index.ts`), shared |
| `pages/` (route components that compose features) | features (public `index.ts`), shared |
| `features/<name>/` (`api.ts`, `components/`, `hooks/`, `types.ts`, `index.ts`) | shared, other features' `index.ts` |
| `shared/` (`ui` shadcn primitives, `lib`, `api`, `config`) | shared |

- Routing: React Router v7 library mode (`createBrowserRouter`), per-route error boundaries.
- Server state: TanStack Query. API types generated from the backend OpenAPI schema (`just gen-api`); health probes are validated with zod because they are outside the schema.
- Theme: dark by default via CSS variables in `src/styles/tokens.css` (provisional until `docs/DESIGN.md` from Stitch).

## Infrastructure
- `docker-compose.yml`: Neo4j 5 Community (7474 browser, 7687 bolt), credentials from `.env`.
- `justfile`: the only documented entry points (`dev`, `backend`, `frontend`, `test`, `lint`, `fmt`, `migrate`, `seed`, `demo`, `eval`, plus `install`, `neo4j`, `gen-api`).
