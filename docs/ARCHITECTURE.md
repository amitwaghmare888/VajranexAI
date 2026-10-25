# VAJRANEX AI: Architecture

Status: Sprint 3A. Pasted text, WhatsApp exports, PDFs, screenshots (local OCR), URL lists and simulated SIM swap events run through the whole pipeline to an explainable report, as a background job with live progress. Links are checked with local heuristics and, per source, threat intelligence (fixtures or live, cached and budgeted). The case workspace has Overview, Evidence, Graph, Claims, Timeline and Report tabs. Sprint 3A added the graph API and an Obsidian-style graph (case tab and a global Graph page), entity profiles, the watchlist with in-app notifications, and campaign detection (see "Sprint 3A" below). The voice agent, the IPQS phone agent, Neo4j and the Provenance tab come later.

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
| `repositories/` | SQLModel tables in `models.py`: tenancy and auth (`workspaces`, `users`, `refresh_tokens`) and provenance (`cases`, `evidence`, `tool_runs`, `artifacts`, `claims`, `claim_support`, `anomalies`, `audit_log`), investigation jobs (`investigation_runs`, `investigation_events`), the SQLite knowledge graph (`kg_nodes`, `kg_edges`), the watchlist (`watchlist_entries`, `watchlist_matches`), in-app `notifications`, the response cache (`llm_cache`), threat-intelligence usage (`ti_usage`) and claim feedback (`claim_feedback`), with one repository per table. `workspaces.offline_mode` is the workspace's offline switch. Every workspace-owned row has `workspace_id` (foreign key to `workspaces`, cascade on delete); reads from another workspace behave like missing rows. Artifacts carry the SHA-256 of the evidence their tool run read; a claim must cite at least one artifact of its own case. Repositories flush, services commit. SQLite foreign keys are enabled per connection (disabled only while migrating) |
| `tools/pii_mask.py` | Reversible masking before LLM prompts: `<PHONE_n>`, `<EMAIL_n>`, `<UPI_n>`, `<ACCOUNT_n>`, `<CARD_n>` (Luhn), `<AADHAAR_n>`; works on English, Hinglish and Hindi text; `unmask(mask(t)) == t`; `unmask_json` restores identifiers inside a whole JSON answer |
| `infra/` | Adapters for external systems: database engine/probe, the in-memory sliding-window rate limiter, the response cache (`cache.py`), the OmniRoute client (`llm.py`, `llm_prompt.py`) and its readiness probe (`llm_probe.py`), evidence file storage (`storage.py`), the child-process parser runner with a deadline (`isolated.py`) and the threat-intelligence clients (`threat_intel/`); Neo4j later |
| `decide/` | Decision layer: typed Choice/Score/Noul answers with probabilities from the rules, Laya or LLM backend (see below) |
| `tools/scam_patterns.py`, `tools/identifiers.py` | KAVACH-ported scam patterns (with attribution) plus Hinglish, Hindi, OTP, KYC and authority patterns; local identifier extraction (phones, emails, URLs and domains, UPI IDs, accounts, amounts), normalised with `core/normalize` |
| `tools/url_intel.py`, `tools/telecom_sim.py` | KAVACH ports (attribution headers, see `docs/ATTRIBUTION.md`): local URL heuristics with a brand look-alike check and brand mentions; the SIM swap simulation. Also `filetype.py` (magic bytes), `whatsapp_parser.py`, `pdf_meta.py`, `ocr.py` |
| `agents/` | `TextAgent` (text, chat), `DocumentAgent` (pdf), `UrlAgent` (url, and links found by other agents), `TelecomAgent` (telecom_event) and `REGISTRY`. Each agent returns an `AgentFinding`; see "Investigation pipeline" and "Sprint 2" |
| `orchestrator/` | `pipeline.py` (nodes, runner, `ingest`), `nodes.py` (agents, kg_write, corroborate, stage nodes), `report_node.py`, `provenance.py` (tool runs and artifacts bound to the run), `build.py` (assembly), `contracts.py` (the worker's view). ADR 0003 |
| `kg/` | `GraphStore` contract and `rows_for_finding` (`store.py`), `SqliteGraphStore` (default), Neo4j stub |
| `corroboration/` | Claim templates as data (`templates.py`) and the noisy-OR engine (`engine.py`) |
| `stages/` | Taxonomy S1 to S8, `config.yaml` (weights, threshold, prior matrix, boosts), classifier and predictor |
| `report/` | Deterministic `CaseReport` builder, `actions.yaml`, fact-checked LLM narrative (identifiers in the narrative must be the report's; a bare domain may match a reported domain or URL host; typographic hyphens and spaces are normalised) |
| `campaigns/` | Campaign detection (`detection.py`, `similarity.py`, `config.yaml`): pure functions linking cases by shared identifiers or TF-IDF text similarity, connected components and label propagation |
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
- Required: `database`: reachable and at the Alembic head (`infra/migrations.py`); otherwise `fail` with "Database not migrated: run just migrate", and starting an investigation (or any API call that hits a missing table) answers 503 `database_not_migrated`. `just dev` runs `just migrate` first.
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

## Investigation pipeline (Sprint 1)
Evidence intake: `POST /api/v1/cases`, then `POST /cases/{id}/evidence`. Pasted text is kept in `evidence.content_text`; `sha256` is taken over its UTF-8 bytes before anything else. Viewers are read-only, and creates are audited.

Jobs (reliability-jobs skill):
- `POST /cases/{id}/investigations` creates an `investigation_runs` row and returns 202. If a run is already queued or running, it returns that run instead.
- `services/investigation_worker.py` is an asyncio queue served by `INVESTIGATION_CONCURRENCY` tasks (default 2), started in the lifespan.
- Each run has a whole-run deadline (`INVESTIGATION_TIMEOUT_SECONDS`); each node has its own (`INVESTIGATION_NODE_TIMEOUT_SECONDS`).
- Every node transition is stored in `investigation_events` (`seq` per run).
- `GET /investigations/{id}/events` (SSE) replays stored events after `Last-Event-ID`, then streams live ones, and ends after the final `run` event.
- At startup, runs left queued or running are marked failed ("Interrupted by a server restart").

Nodes (ADR 0003). Each node records tool runs (linked to the run, outcome metadata in `tool_runs.meta_json`) and artifacts:

| Node | Does |
|---|---|
| `ingest` | Re-hashes every evidence item and fails on a mismatch |
| `agents` | `TextAgent`: four tool runs, each its own signal family: `scam_patterns` (`pattern_rules`), `identifier_extractor` (entities), `decision_layer` (`decide`; nouls >= 0.45 become signals, >= 0.75 at full severity; the stage choice becomes a hint), `llm_extraction` (`llm`, optional `vx-extract`: organisations, roles and indicators, kept only when their quoted span is in the text). A failing agent becomes a limitation, not a failed run |
| `kg_write` | Merges nodes (`<type>:<value>`, unique per workspace) and edges (unique per endpoints, relation and case; each cites its artifact). Then reads `graph_features` and `shared_entities` |
| `corroborate` | Templates: coordinated scam indicators, payment request (T1657), credential or OTP request (T1598, T1111), identifier reuse (graph family; real identifiers only), named organisation (CONTEXT). Noisy-OR over family maxima, capped at 0.97. CONFIRMED needs two or more families and 0.8. Claims are stored per run with `claim_support` rows |
| `classify_stage` | Stage score = 0.6 x hint confidence + status weight x confidence of staged claims. Hints already behind a claim are not counted again. Reached at 0.5; current = latest reached stage |
| `predict_next` | Prior row of the current stage (documented in `docs/REPORT_NOTES.md`) times graph-feature boosts, renormalised, top 2 with reasons |
| `build_report` | Deterministic `CaseReport`, narrative via `vx-narrate` (fact-checked, template fallback), case summary columns updated for the Cases list |

Read side: `GET /cases/{id}/report` (latest succeeded run), `GET /cases/{id}/graph` (see Sprint 3A), `GET /cases/{id}/investigations`.

Reliability (Sprint 3A): once a run is claimed, the first event write and everything after it run inside the whole-run deadline; any failure (a failing event write included) fails the run with a clear message, and a late finish never overwrites it. A running run with no event for `INVESTIGATION_STALL_SECONDS` (60) is replaced when the case is started again (the case page offers Retry after the same silence).

Golden case: `backend/tests/golden/fake_job_hinglish/` (message and expected result), tested offline in `tests/golden/test_fake_job_hinglish.py`. End-to-end: `frontend/e2e/golden-case.e2e.ts` (`just e2e`, Playwright on the installed Edge).

## Sprint 2: evidence types, threat intelligence and claims

### Evidence intake (never calls an external service)
- `POST /cases/{id}/evidence/files`: one multipart file, typed by magic bytes against an allow-list (txt, pdf, png, jpg, webp, wav, mp3, ogg, opus, m4a), 20 MB per file and 100 MB per case, SHA-256 of the raw bytes first, duplicates return the existing item, stored as `<workspace>/<case>/<sha256>.<ext>` under `UPLOAD_DIR` (keep it short on Windows: the full path must stay under 260 characters). PDFs, images and audio are probed in a child process with a deadline. Downloads are always attachments. Storage errors are a 503 `storage_unavailable`.
- A WhatsApp export becomes a `chat` item with one derived `message` item per message (sender, UTC time, text, own hash). A screenshot is read with local Tesseract OCR into a derived `text` item (origin `ocr`); without Tesseract the image keeps its hash and the report says so. A PDF is dated by its creation date.
- `POST /cases/{id}/evidence/urls`: one `url` item per canonical URL (defanged forms accepted), never fetched.
- `POST /cases/{id}/evidence/telecom-simulation` (admin and investigator): the four events of KAVACH's SIM swap simulation as `telecom_event` items. The text is the event record's JSON (hashed, verified at ingest); metadata, API (`simulated: true`) and UI mark them Simulated; each is audited.
- `GET /cases/{id}/timeline`: evidence in the order it happened (message time, document date, event time, else when added), with stage hints.

### Agents
| Agent | Evidence | Tool runs, families and output |
|---|---|---|
| `TextAgent` | text, chat, OCR text | pattern rules (`lexical`, or `ocr` for OCR text), identifiers, decision layer (the answering backend's family), optional LLM extraction (`llm`); organisations from "Pvt Ltd" names and known brand names outside links (`company_mention`, `brand_mention`) |
| `DocumentAgent` | pdf | text and metadata in a child process, metadata anomalies (`document`, CONTEXT template), embedded links, then the text agent on the extracted text |
| `UrlAgent` | url, and every link other agents found (each once per run) | `url_heuristics` (`url_heuristic`), then one `threat_intel` tool run and `ti_verdict` artifact per source (`virustotal`, `safe_browsing`, `urlhaus`, `ipqs_url`, then `abuseipdb` for IPs). URL -HOSTED_ON-> Domain -RESOLVES_TO-> IP; IPs only from IP hosts or VirusTotal's recorded DNS answers (citing that verdict). S3 hints for malicious or look-alike links |
| `TelecomAgent` | telecom_event | one `telecom_events` run per event (`telecom`), Phone -SIM_EVENT-> Device, S6 hint, a report note that the events are simulated |

Signals carry an optional `subject` (the canonical URL for link signals). `AgentContext.note` adds each report limitation once. A source that cannot answer (not configured, over budget, rate limited, circuit open, error, offline) becomes a limitation.

### Threat intelligence (`infra/threat_intel`)
One adapter per source returns `{source, verdict, score, raw_ref}` plus detail. Answer order per (source, indicator): disabled (server off, or the workspace offline unless the answer is already cached), fixture (`USE_FIXTURES`), not configured, cached (24 h, SQLite), circuit open (3 failures skip 5 minutes), over budget (90% of the daily or monthly quota; IPQS URL and phone share one), rate limited, live (8 s timeout). Nothing raises. Keys travel in headers or form bodies, never URLs, and are never logged or returned by the API. Usage per source and period is in `ti_usage`.

### Corroboration templates (engine version 2)
| Template | Families | Stage, MITRE |
|---|---|---|
| Coordinated scam indicators | patterns, decision layer, LLM | T1566 |
| Payment request | patterns, decision layer, LLM | S7, T1657 |
| Credential, OTP or KYC request | patterns, decision layer, LLM | S4, T1598, T1111 |
| Link is a known malicious or phishing URL (per link; needs a threat-intel verdict) | virustotal, safe_browsing, urlhaus, ipqs_url, url_heuristic | S3, T1566 |
| Lookalike domain impersonates a brand (look-alike heuristic plus the evidence naming the same brand) | url_heuristic, lexical or llm | S5, T1583.001, T1656 |
| Possible SIM swap on the victim's number | telecom | S6, T1451 |
| Document metadata anomalies (CONTEXT) | document | |
| Identifier reuse | kg_cross_case | |
| Names an organisation (CONTEXT) | lexical or llm | |

### Offline mode
`PUT /api/v1/workspace/offline-mode` (admins, audited) sets `workspaces.offline_mode`. The ingest node turns it into `RunState.allow_external = False`: no threat-intelligence call (cached answers are still used), no LLM extraction, no LLM decision backend (rules answer; Laya is local), no LLM narrative, and a report limitation.

### Claims and settings APIs
- `GET /cases/{id}/claims`: the latest run's claims with their corroboration chain (family, weight, tool and source, verdict label, tool run time, artifact ID, evidence name and SHA-256, and an excerpt with the matched span's offsets).
- `POST /claims/{id}/feedback` (admin and investigator): Confirm or Reject, stored in `claim_feedback` with user and time for evaluation, audited, never changing the claim.
- `GET /workspace/integrations`: per source, key configured or not, mode, circuit, usage against budget and period, over budget, cache hits and failures; AI gateway and decision model readiness.
- Report URL identifiers list the threat-intel sources that flagged them.

### Golden cases
`fake_job_hinglish` (one message, offline), `whatsapp_job_scam` (chat, PDF and screenshot), `phishing_link_case` (look-alike bank link and Google's Safe Browsing test page; with fixtures and with threat intelligence off). Each pins claims with exact confidences, reached stages and the top-2 prediction.

## Sprint 3A: graph, entity profiles, watchlist and campaigns

### Graph API (`services/graph_service.py`, `kg/graph_view.py`)
- `GET /api/v1/cases/{id}/graph?depth=1..3`: the case (1), plus cases sharing a real identifier with it (2) and with those (3). `GET /api/v1/graph`: the workspace graph. `GET /api/v1/graph/nodes/{key}/neighbourhood?depth=1..2`.
- Stored per-case edges merge into one view edge per (source, relation, target) with its `case_ids` and first `artifact_id`. Views are capped at 2,000 nodes (`truncated`, `total_nodes`); kept first: the focus node, Case nodes, then by degree.
- Nodes: `key`, `type`, safe `label` (`core.normalize.safe_label`: phones masked, links defanged; cases by reference; evidence by kind), `value`, `degree`, `risk`, `case_count`, `cross_case` (only `LINK_IDENTIFIER_TYPES`), the latest answered `threat_intel` verdict per source, `case_id`, `watchlist` (entry, status, note).

### Entity profiles (`services/entity_service.py`)
`GET /api/v1/entities/{key}`: the node, first and last seen, roles (from its type and relations), the cases mentioning it, every answered threat-intel verdict, the claims of those cases' latest runs that rest on its artifacts or name it, and up to 20 evidence excerpts with the evidence SHA-256.

### Watchlist and notifications (`services/watchlist_service.py`, `orchestrator/watchlist.py`)
- `GET/POST /api/v1/watchlist`, `PATCH/DELETE /api/v1/watchlist/{id}` (writes: admin and investigator; audited with the key and status, never the note). Values are normalised like extracted identifiers; a duplicate is 409.
- The corroborate node looks up the run's real identifiers: each hit is a `watchlist_lookup` artifact, a claim of the single `watchlist` family (malicious 0.85 HIGH, suspicious 0.60 MEDIUM; never CONFIRMED alone), a `watchlist_matches` row and, on a case's first match of an entry, a notification for every active member.
- `GET /api/v1/notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`: per user, with read state.

### Campaigns (`app/campaigns`, `services/campaign_service.py`)
Cases at MEDIUM risk or above are linked by a shared Phone, Account, Domain or Email, or by a TF-IDF cosine of at least 0.45 between their evidence texts; groups are connected components, split by label propagation above 12 cases (`campaigns/config.yaml`). `GET /api/v1/campaigns` (name from the dominant organisation or domain, risk, cases, shared identifiers, stages, active span) and `GET /api/v1/campaigns/{id}/graph`. Detection runs per request. Golden fixtures (`tests/golden/campaigns`): pairwise precision and recall 1.00.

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
- Cases (`features/cases`, pages `cases`, `cases/new`, `cases/:caseId`):
  - The Cases list is a table with cursor paging.
  - New case creates the case, adds the pasted evidence and starts the run in one action.
  - New case also takes files (typed and hashed in the browser, uploaded with progress, hash checked against the server's) and a URL list.
  - The case workspace has six tabs (Graph: see Graph below):
    - Overview: fraud lifecycle track, top claims, predicted next stage with reasons, the live investigation checklist from `useInvestigationEvents` (SSE; closes on the final event and refreshes the queries), and identifiers (links flagged by threat intelligence show a verdict badge).
    - Evidence (`features/evidence`): every item with type, size, SHA-256, derived messages, OCR state and download; editors add files, text or URLs and can simulate SIM swap events; simulated items carry a Simulated badge.
    - Claims: claims by status with a severity filter and MITRE chips; the detail panel shows the corroboration chain with the matched span highlighted (rendered as text), the evidence SHA-256, and Confirm or Reject for editors.
    - Timeline: evidence grouped by day in the order it happened, with stage pills.
    - Report: narrative, claims with evidence excerpts rendered as text, actions and limitations.
  - The report is requested only after a run has succeeded, so the console stays free of 404s.
- Graph (`features/graph`): `react-force-graph-2d` canvas (lazy chunk) with live d3-force physics, pin on drag and release on double-click, hover highlight, labels fading with zoom, rings for cross-case, watchlisted and malicious nodes, a toolbar (search and jump, type filter, depth, Local/Global, cross-case, labels, physics), zoom controls, a mini-map and a List view; the inspector; the case Graph tab, the `/graph` page and the entity profile page (`/entities/:key`).
- Watchlist (`features/watchlist`) and notifications (`features/notifications`): the Watchlist page, the Add to watchlist dialog (inspector and profile) and the top-bar bell with the unread count (refreshed when a run finishes).
- Campaigns (`features/campaigns`): campaign cards with a compact stage strip, the campaign graph and member cases.
- Settings (`features/settings`): Integrations (AI gateway with Test connection, decision model, each threat-intel source with key configured or not, status and usage, never a key), Offline mode (switch for admins, read-only for others) and Usage (calls against each budget, cache hits, failures).
- System health (`features/system-status`): Settings lists every readiness check with a human label (Provenance database, LLM gateway (OmniRoute), Decision model), a status (Operational, Off, Unavailable, Failing) as text plus a dot, the backend's detail, and an Optional tag for checks that never block the app.
- Shared data-display components (`shared/ui`, each with a Vitest test): `PageHeader` (title, description, meta line, actions, optional divider), `StatCard` (KPI with meaning-coloured delta, sparkline slot, loading skeleton), `SeverityDot`, `StatusChip` (Confirmed, Inferred, Context), `StagePill` ("S6 · Account takeover", optional probability), `ConfidenceBar` (meter role, two decimals, source tooltip), `MonoText`, `EntityChip`, plus `EmptyState`. Display vocabulary mirroring the backend enums is in `shared/config/fraud.ts`.

## Infrastructure
- `docker-compose.yml`: Neo4j 5 Community (7474 browser, 7687 bolt), credentials from `.env`.
- `justfile`: the only documented entry points (`dev`, `backend`, `frontend`, `test`, `e2e`, `lint`, `fmt`, `migrate`, `seed`, `demo`, `eval`, plus `install`, `neo4j`, `gen-api`).

## Final features: Quick Check, workspace and security settings, printable report

- **Quick Check** (`POST /api/v1/quick-check`, any role). `QuickCheckService` runs the same pipeline object the worker runs (`app.state.pipeline`) on a throwaway in-memory SQLite database (`infra.database.create_scratch_engine`). Before the run, `repositories.scratch.copy_workspace_context` copies what an investigation reads from outside its own case: the workspace row (offline mode), the watchlist and the workspace's MENTIONS edges with their nodes (cross-case reuse). The scratch database is dropped after the answer, so the case, evidence, tool runs, artifacts, claims, graph rows, watchlist matches and notifications of the check never reach the main database. LLM and threat-intelligence calls keep using the main database for their cache and budgets. The only row written is an audit entry (`quick_check`, input kind and risk level, never the text). Per-user limit `QUICK_CHECK_RATE_LIMIT_ATTEMPTS` per `QUICK_CHECK_RATE_LIMIT_WINDOW_SECONDS` (10 per 60 s; 429 with Retry-After), at most `QUICK_CHECK_MAX_CHARS` (4,000). The response masks phones and defangs links. A whole input that is one link becomes a `url` item, anything else pasted text, exactly as a case would store it; a test compares the answer with an investigation of the same text.
- **Workspace** (`PATCH /workspace`, `GET /workspace/members`, `PATCH /workspace/members/{id}`). `WorkspaceService` renames the workspace and changes a member's role or active state (admins, never their own account, never leaving no active admin), each audited (`update`, `role_change`, `deactivate`, `reactivate`). Deactivation revokes the member's refresh tokens; `authenticate` already refuses inactive users on every request. "Last active" is the newest refresh token issued to the member (sign-in or session refresh). No email invitations (future scope).
- **Security.** `POST /auth/password` needs the current password (the sign-in rate limit applies to guesses), follows the sign-up policy, revokes every refresh token of the user and sets `users.sessions_valid_after` (migration `9d2f6a1b4c70`): access tokens issued before it are refused, so other sessions end at once while this one gets new cookies. `GET /workspace/audit-log` now returns `{items, next_cursor}` with `action` and `actor` filters and the actor's name and email.
- **Printable report.** `/cases/:id/report/print` (frontend only) reads the report, the claims with their chains, the evidence and the case, forces the light theme and prints with `@page` margin boxes for the running header and footer (`features/cases/lib/print-page.ts`, values escaped as CSS strings).

