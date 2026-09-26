# VAJRANEX AI: Architecture

Status: Sprint 0 foundation (scaffold, provenance, auth, design system, LLM client and decision layer). Other modules are empty packages; this page grows as they are implemented.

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
| `repositories/` | SQLModel tables in `models.py`: tenancy and auth (`workspaces`, `users`, `refresh_tokens`) and provenance (`cases`, `evidence`, `tool_runs`, `artifacts`, `claims`, `claim_support`, `anomalies`, `audit_log`) and one repository per table. Every workspace-owned row has `workspace_id` (foreign key to `workspaces`, cascade on delete); reads from another workspace behave like missing rows. Artifacts carry the SHA-256 of the evidence their tool run read; a claim must cite at least one artifact of its own case. Repositories flush, services commit. SQLite foreign keys are enabled per connection (disabled only while migrating) |
| `tools/pii_mask.py` | Reversible masking before LLM prompts: `<PHONE_n>`, `<EMAIL_n>`, `<UPI_n>`, `<ACCOUNT_n>`, `<CARD_n>` (Luhn), `<AADHAAR_n>`; works on English, Hinglish and Hindi text; `unmask(mask(t)) == t`; `unmask_json` restores identifiers inside a whole JSON answer |
| `infra/` | Adapters for external systems: database engine/probe, the in-memory sliding-window rate limiter, the response cache (`cache.py`), the OmniRoute client (`llm.py`, `llm_prompt.py`) and its readiness probe (`llm_probe.py`); Neo4j, threat intel and storage later |
| `decide/` | Decision layer: typed Choice/Score/Noul answers with probabilities from the rules, Laya or LLM backend (see below) |
| domain modules | `agents`, `tools`, `ml`, `decide`, `kg`, `orchestrator`, `corroboration`, `stages`, `report` (see the vajranex-architecture skill) |

Contracts:
1. Layers: lower layers never import higher ones.
2. Only `api` (and `main`) may import `fastapi`/`starlette`.
3. Routers never import `repositories` or `infra` directly; they receive services via `api/deps.py`.

## Auth, workspaces and audit
See ADR 0002 for the reasoning.

- **Tenancy.** Each user belongs to one workspace, with one role: `admin`, `investigator` or `viewer`. Signing up creates a new workspace and makes the user its admin. `just seed` creates a demo workspace with an admin and an investigator from `DEMO_*` settings; it is idempotent and never resets passwords.
- **Sessions.** `/api/v1/auth` provides `csrf`, `signup`, `login`, `refresh`, `logout`, `session` and `me`. `GET /auth/session` always answers 200 (`{authenticated: false, can_refresh}` or the account) so the signed-out app makes no failing requests; `can_refresh` only reports that a refresh cookie was sent. `GET /auth/me` keeps returning 401 without a session. Sessions are httpOnly cookies:
  - `vx_access`: 15-minute JWT, `Path=/api`.
  - `vx_refresh`: 7-day JWT, `Path=/api/v1/auth`, single-use with rotation. Reuse after the 10-second grace window revokes the whole family.
- **Signing key.** `core/security.py` holds argon2id hashing, the JWT codec (expiry checked against an injected clock) and CSRF token signing. `JWT_SECRET` is required in production; in development it is persisted once to `backend/var/.secret_key`.
- **CSRF.** `CsrfMiddleware` rejects POST, PUT, PATCH and DELETE under `/api/` unless `X-CSRF-Token` equals the signed `vx_csrf` cookie (403 `csrf_failed`).
- **Request dependencies** in `api/deps.py`:
  - `get_session`: one SQLModel session per request; services commit.
  - `get_current_principal` (`CurrentPrincipal`): 401 without a valid session. It re-reads the user every request, so deactivation and role changes apply immediately.
  - `require_role(...)`: 403 for the wrong role.
- **Workspace scoping.** Routers pass `principal.workspace_id` to services. Another workspace's rows return 404, the same as a missing row.
- **Audit.** `AuditService` writes `signup`, `login`, `login_failed` (reason plus a SHA-256 of the email, never the typed text), `logout` and `token_reuse` rows with the client IP. Admins read them at `GET /api/v1/workspace/audit-log`.
- **Rate limits.** Sign-in allows 5 attempts per minute per IP and email; sign-up allows 5 per minute per IP. Limited requests get 429 with `Retry-After`. Failures use generic messages.

Health: `GET /health/live` (process up, no dependency checks) and `GET /health/ready` (200 when every required check passes, 503 with per-check detail otherwise).
- Required: `database`.
- Optional, marked `"optional": true`, never cause a 503 (offline mode is a supported state):
  - `llm_gateway`: `disabled` when `LLM_ENABLED=false`; otherwise `GET /v1/models` with a 5 s timeout, cached for 60 s, so readiness polling never spends quota.
  - `decision_model`: `disabled` for the rules backend, `ok` with checkpoint and short revision when Laya is loaded, `unavailable` (with the reason) when Laya could not load or the LLM gateway is down. The rules backend answers in both unavailable cases.
- Neo4j joins in the KG sprint.

## LLM client, response cache and decision layer
See the free-tier-llm and jev-decision-layer skills and ADR 0001.

### Response cache (`infra/cache.py`, table `llm_cache`)
- One row per external answer: `key` (SHA-256 of namespace and input parts), `namespace` (`llm`, `decide`), `value` (JSON), `created_at`.
- Keys are built from PII-masked input and values hold masked output, so the table holds no identifiers. It is global, not per workspace, for that reason.
- Read and write errors are logged and treated as misses; the cache can never break a call.

### OmniRoute client (`infra/llm.py`)
- `LlmClient.structured(task, text, schema, combo=None) -> LlmResult` posts to OmniRoute's OpenAI-compatible `/chat/completions` with `httpx2`. It does not use the `openai` SDK: the SDK was not added as a dependency.
- Default combo `vx-extract`; reports use `vx-narrate`.
- Steps per call:
  1. Offline (`LLM_ENABLED=false`): return at once with `outcome="disabled"`.
  2. Mask PII (`tools/pii_mask.py`) and truncate to 6,000 characters (head, tail and signal lines).
  3. Look up the cache (key includes prompt version, combo, task, schema JSON and masked text).
  4. Under `asyncio.Semaphore(LLM_MAX_CONCURRENCY)` and `LLM_TIMEOUT_SECONDS`: `temperature=0`, `response_format=json_object` plus the JSON schema and rules in the system prompt. A 400 that blames JSON mode switches that combo to prompt-only JSON.
  5. Strip code fences and prose, validate with Pydantic; one retry that tells the model the validation error.
  6. Cache the masked answer, restore identifiers (`unmask_json`), validate again.
- Never raises. `value` is None on `disabled`, `timeout`, `gateway_error` or `invalid_output`, and the caller uses its rule-based fallback.
- `LlmCallMeta` records combo, answering model (from the gateway's `model` field), latency, prompt and completion tokens, attempts, first-try validation and cache hits. It is logged (never the text) and is ready for tool_runs.

### Decision layer (`decide/`)
| Module | Role |
|---|---|
| `types.py` | `Choice`, `Score`, `Noul` questions; `Answer` (value, probabilities summing to 1, `self_reported`, `calibrated`); `DecisionResult` (backend, model, revision, calibration version, chunks, latency, cache hit, `fallback_from`) |
| `base.py` | `DecisionBackend` protocol: `name`, `model`, `revision`, `context_tokens`, `count_tokens`, `answer(states, questions)`; `DecisionBackendError` |
| `questions.py` | The VAJRANEX set: `stage` choice (S1 to S8, `benign`, `other`), nine positively phrased nouls, `manipulation_intensity` score (4 levels). `QUESTION_SET_VERSION` is part of every cache key |
| `calibration.py` | Per question: noul `sigmoid(logit(p)/T + b)`, choice/score `softmax(log p / T + b_i)`. Read from `decide/calibration.json`, applied only to the model and revision it was fitted for; identity when absent |
| `chunking.py` | Splits text to the backend's context (lines, then sentences, then words; 10% overlap). Merge: noul max, choice average weighted by chunk `is_fraud_related`, score max |
| `service.py` | `DecisionService.decide(text, entity_types)`: mask, state = masked text plus known entity types, cache, chunk, backend, merge, calibrate, log. Any backend error means the rules backend answers and `fallback_from` names the failed one. `create_decision_service(settings, ...)` picks the backend from `DECIDE_BACKEND` |
| `backends/rules_backend.py`, `rules_patterns.py` | Deterministic English, Hinglish and Hindi cues with noisy-OR weights and negation handling ("do not share your OTP"). Always available; the default and the fallback |
| `backends/laya_backend.py` | `laya.Agent.predict_batch` in a worker thread, one batched call for all chunks. The checkpoint is downloaded at the pinned revision with `huggingface_hub.snapshot_download(revision=...)` because `Agent` has no revision argument. `laya` is imported lazily from the optional `ml` group; if it is missing, startup logs the reason and the service runs on rules |
| `backends/llm_backend.py` | One structured call per state through `LlmClient`; probabilities are marked `self_reported` |

- Laya loads once in the FastAPI lifespan, only when `DECIDE_BACKEND=laya`. The state budget is `max_len - head_max_len - 16` tokens (752 for laya-multilingual).
- The decision layer is one signal family. Its answers never confirm a claim alone, and the text it reads is treated as adversarial.

App wiring: the lifespan builds `ResponseCache`, `LlmClient`, `LlmGatewayProbe` and the `DecisionService` on `app.state`. `api/deps.py` exposes `LlmClientDep` and `DecisionServiceDep`.

Migrations: Alembic (`backend/alembic`), URL taken from `Settings`, `render_as_batch=True` for SQLite, deterministic constraint names via a naming convention. `tests/integration/test_migrations.py` checks that `upgrade head` matches the models exactly.

## Frontend (`frontend/src`)
Feature-sliced, enforced by `eslint-plugin-boundaries` (`frontend/eslint.config.js`):

| Layer | May import |
|---|---|
| `app/` (router, providers, layout shell, error boundary) | pages, features (public `index.ts`), shared |
| `pages/` (route components that compose features) | features (public `index.ts`), shared |
| `features/<name>/` (`api.ts`, `components/`, `hooks/`, `types.ts`, `index.ts`) | shared, other features' `index.ts` |
| `shared/` (`ui` shadcn primitives, `lib`, `api`, `config`) | shared |

- Routing: React Router v7 library mode (`createBrowserRouter`), per-route error boundaries. Every page, the authenticated shell and the auth pages are `React.lazy` chunks behind `Suspense` with layout-shaped skeletons (`app/route-skeletons.tsx`, `SessionSkeleton`). `vite.config.ts` groups vendor code into stable chunks (react/router, radix, tanstack, forms), so no chunk exceeds 500 kB.
- Server state: TanStack Query. API types generated from the backend OpenAPI schema (`just gen-api`); health probes are validated with zod because they are outside the schema.
- API client (`shared/api/client.ts`): `openapi-fetch` with `createAuthFetch`, which sends cookies, adds `X-CSRF-Token` to unsafe requests (token fetched once and kept in memory, re-fetched on `csrf_failed`) and, on a 401, performs one single-flight `POST /auth/refresh` shared by all concurrent requests before retrying them. The same single-flight `refreshSession` is exported for the session query.
- Auth (`features/auth`): `useMe` (`GET /auth/session`, `null` when signed out; refreshes once when `can_refresh`) is the auth state. `RequireAuth` wraps the app shell and sends signed-out visitors to `/sign-in?next=<path>` (only same-app paths are honoured after sign-in). Sign in / Sign up use react-hook-form + zod with the backend's password policy message, in a split layout with the canvas graph globe (`graph-globe.tsx`; geometry in `lib/globe-math.ts`, drawing in `lib/globe-renderer.ts`).
- Design system: `docs/DESIGN.md` is the source of truth; `src/styles/tokens.css` implements it (canvas and surface 1-3, hairline and strong borders, three text levels, one indigo accent with hover/pressed/subtle, translucent `material-bar`/`material-popover` utilities for the top bar, popovers, dialogs and palette, and data-only severity, claim-status, entity and status colours) for dark (default) and light themes. Radii: 6px chips, 8px controls, 12px cards.
- App shell (`app/layout`): 240px sidebar or 56px icon rail (Ctrl+B, remembered per browser via `shared/lib/use-local-storage-state.ts`), workspace name in the header, user menu and API status in the footer; 48px translucent top bar with breadcrumb, search field that opens the command palette (Ctrl+K), notifications and theme toggle.
- Brand: `shared/ui/logo-mark.tsx` renders the vajra mark inline (gradient ids from `useId`; at 20px and below a simplified variant without the thin facet lines) in the sidebar header, auth brand panel and session skeleton. The favicon is the simplified mark. Guide: `docs/brand/README.md`.
- System health (`features/system-status`): Settings lists every readiness check with a human label (Provenance database, LLM gateway (OmniRoute), Decision model), a status (Operational, Off, Unavailable, Failing) as text plus a dot, the backend's detail, and an Optional tag for checks that never block the app.
- Shared data-display components (`shared/ui`, each with a Vitest test): `PageHeader` (title, description, meta line, actions, optional divider), `StatCard` (KPI with meaning-coloured delta, sparkline slot, loading skeleton), `SeverityDot`, `StatusChip` (Confirmed, Inferred, Context), `StagePill` ("S6 · Account takeover", optional probability), `ConfidenceBar` (meter role, two decimals, source tooltip), `MonoText`, `EntityChip`, plus `EmptyState`. Display vocabulary mirroring the backend enums is in `shared/config/fraud.ts`.

## Infrastructure
- `docker-compose.yml`: Neo4j 5 Community (7474 browser, 7687 bolt), credentials from `.env`.
- `justfile`: the only documented entry points (`dev`, `backend`, `frontend`, `test`, `lint`, `fmt`, `migrate`, `seed`, `demo`, `eval`, plus `install`, `neo4j`, `gen-api`).
