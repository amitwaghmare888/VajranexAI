# Session log: Sprint 1 vertical slice (paste text to explainable report)

Dates: 2026-09-27. Two sessions: the first stopped at the usage limit after preparation; the second built steps 1 to 12.

Branch: `feat/sprint1-vertical-slice`, created from an up-to-date `main` at `b069b21`, which includes the brand mark and P4. It is pushed. Nothing was merged, force-pushed or rewritten, and `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched.

Memory limits were respected:
- Laya and Neo4j were never run (`DECIDE_BACKEND=rules`, SQLite graph store).
- At most one backend and one Vite server ran at a time, against scratch databases only.
- Playwright ran headless.
- Every server and browser was stopped after its check.

## Per-step results

| Step | Result | Commit |
|---|---|---|
| 1. Case and evidence API | `POST/GET /api/v1/cases` (cursor paging, evidence counts) and `GET/POST /cases/{id}/evidence` for pasted `text` or `chat`, SHA-256 of the UTF-8 bytes. Viewers are read-only (403); writes need CSRF; case and evidence creates are audited; other workspaces get 404. Migration: case description, `updated_at` and run-summary columns; evidence text and size, with a backfill for existing rows. 6 API tests. | `0c1f689` |
| 2. Investigation jobs | `investigation_runs` and `investigation_events` tables. In-process asyncio worker (2 concurrent runs) started in the lifespan. `POST /cases/{id}/investigations` returns 202 with the run (or the one in progress). `GET` run and run history. SSE `/investigations/{id}/events` replays stored events after `Last-Event-ID`, then streams live ones. Per-node and whole-run deadlines; restart marks orphaned runs failed. 8 tests (API with a fake pipeline, live subscribe, run timeout, orphan recovery, node timeout). | `6f322eb` |
| 3. Orchestrator | Plain async pipeline of explicit nodes, events per node, commit after every node, `Provenance` recorder linking tool runs to the run. `ingest` re-verifies SHA-256. ADR 0003 records why not LangGraph yet. | `e79cba2` |
| 4. Text agent and tools | `tools/scam_patterns.py`: the 12 KAVACH patterns ported with the attribution header, plus 11 Hinglish, Hindi, OTP, KYC and authority patterns. `tools/identifiers.py`: phones, emails, URLs and domains, UPI IDs, accounts, amounts. The text agent makes four tool runs (pattern rules, identifiers, decision layer, optional vx-extract LLM) with decision and LLM metadata in `tool_runs.meta_json`, and returns an `AgentFinding`. Tests: patterns, identifiers, agent (three families, spans verified, offline path, no raw PII to the LLM). Pushed. | `fd737ed` |
| 5. Knowledge graph | `GraphStore` contract; SQLite store (`kg_nodes` unique per workspace and key, `kg_edges` unique per endpoints, relation and case, edges cite artifacts); Neo4j stub that falls back to SQLite with a limitation. Queries `case_subgraph` (Cytoscape JSON, also `GET /cases/{id}/graph`), `shared_entities` (within the workspace only) and `graph_features`. Tests include idempotent re-runs and workspace isolation. | `4458483` |
| 6. Corroboration | Templates as data: coordinated scam indicators, payment request (T1657), credential or OTP request (T1598, T1111), identifier reuse, named organisation (CONTEXT). Noisy-OR over family maxima, capped at 0.97. CONFIRMED needs two families and 0.8. `claim_support` rows are mandatory. Tests check exact confidences. | `360c93e`, `66af131` |
| 7. Stage and prediction | Taxonomy; `stages/config.yaml` (weights, threshold 0.5, documented prior matrix, graph-feature boosts; sources in `docs/REPORT_NOTES.md`); classifier and top-2 predictor with reasons. Deterministic. Tests include the skill's "SIM events and credential harvest predict S6". | `20e7087` |
| 8. Report | Deterministic `CaseReport`: risk from claim severities, rationale, stages, claims with support excerpts, identifiers, actions from `report/actions.yaml`, mandatory limitations. The `vx-narrate` narrative is fact-checked against the report's identifiers and a 180-word limit, regenerated once, then falls back to a template. `GET /cases/{id}/report`. Tests, plus a full HTTP run through the real offline pipeline. Pushed. | `b4b4861` |
| 9 and 10. Frontend | Cases list; New case (one action: create, add evidence, start run); case workspace with Overview (lifecycle track, top claims, predicted next with reasons, live SSE checklist, identifiers) and a Report tab. Loading, empty and error states everywhere. 8 Vitest route tests. One combined commit (see Decisions). | `7d8d740` |
| 11. Golden case and E2E | `backend/tests/golden/fake_job_hinglish/` (message and expected result) and a backend test running the whole pipeline after a prior case that shares the phone. `frontend/e2e/golden-case.e2e.ts` (Playwright on the installed Edge). | `c4fe9c8` |
| 12. Verification and docs | Live E2E runs found five issues, fixed in `4fde000`. ARCHITECTURE.md, justfile `e2e` recipe, this log. | `4fde000`, final commit |

## Golden case output (offline, rules, as the backend golden test asserts)

- **Message:** a synthetic Hinglish fake job offer. It promises daily earnings, waives the interview, pushes urgency, moves to WhatsApp, and gives an "official" UPI ID (`hr.technova@okaxis`) and a lookalike domain (`technova-careers.in`). The phone is fake: `+91 98765 43210`.
- **Identifiers:** Phone `+919876543210`, URL `http://technova-careers.in/apply`, Domain `technova-careers.in`, Account (UPI) `hr.technova@okaxis`, Organization "TechNova Solutions Pvt Ltd".
- **Claims:**
  - Message shows coordinated scam indicators: CONFIRMED 0.97 (pattern rules plus decision layer).
  - Phone reused in the prior case: INFERRED 0.60.
  - Message names the organisation: CONTEXT 0.50.
  - No payment or credential claim.
- **Stages:** S1 and S2 reached; current **S2 Social engineering**.
- **Prediction:** **S7 Financial exploitation 0.46** (prior 0.40 × 1.5 for the UPI ID), then S3 Phishing delivery 0.25 (link boost).
- **Risk:** CRITICAL (a HIGH claim raised one level when CONFIRMED).
- **Speed:** the offline pipeline runs in well under a second (the test's limit is 45 s).

## Live LLM (final E2E runs; OmniRoute from `.env`, scratch database)

| Call | Answered by | Latency | Notes |
|---|---|---|---|
| `vx-extract`, golden message | `gemini-3.1-flash-lite` | 12.4 s | 685/133 tokens, valid JSON first time; cache hits on repeats (3 to 11 ms) |
| `vx-narrate`, full report JSON (before the fix) | `gemini-3-flash-preview` once, otherwise none | 7.4 s once; 45 s timeout on 3 of 4 runs | The input was truncated (report JSON over 6,000 characters) |
| `vx-narrate`, compact fact sheet (after the fix) | `nvidia/nemotron-3-ultra-550b-a55b` | 44.5 s, then a 45 s timeout on the retry | Not truncated (811 prompt tokens). The answer (1,172 completion tokens) failed the fact check; the template was used |

- **Run durations:** whole runs took 45 to 58 s live, and 1.7 min on the last run because of the two narrate calls.
- **Offline:** under a second.
- **Every run succeeded.** When the narrative failed, the report used the template.

## Decisions made on your behalf

1. **Pasted text lives in the evidence row** (`evidence.content_text`), not in a file store; the SHA-256 is over its UTF-8 bytes. Files (Sprint 2) will use `storage_path`.
2. **One migration per feature:**
   - case intake;
   - investigation runs (also run links on `tool_runs` and `claims`, and `tool_runs.meta_json`);
   - knowledge graph.
   Every non-null column added to an existing table is backfilled.
3. **Test fixtures.** The signed-in API client fixtures moved from `tests/integration/auth/conftest.py` to `tests/integration/conftest.py` for reuse. `tests/helpers.py` holds pipeline helpers (seeded case, fake LLM gateway, rules decisions).
4. **SQLite writer discipline.** The pipeline commits after every node and before awaiting LLM or decision calls, so two concurrent runs never block each other on SQLite's single writer.
5. **Worker.** A second start while a run is active returns that run (idempotent), not 409. Startup recovery logs and skips an unmigrated database instead of failing startup.
6. **Shared contracts gained optional fields:** `Entity.artifact_id` and `Relation.artifact_id`, so graph edges can cite artifacts. `StageAssessment`, `StagePrediction` and the `CaseReport` family are in `core/schemas.py`.
7. **Stage hints.** There is one hint per stage and source; repeated hits of a source combine by noisy-OR. The classifier sums weighted hints and staged claims, as the skill says.
8. **Family independence.** The decision layer (rules backend) and the pattern rules count as independent families, as the task specifies. Both are keyword heuristics, though, with different cue sets and authors. This is recorded as a limitation in every report ("The decision layer used its rules backend…").
9. **Knowledge graph** nodes and edges are scoped per workspace, so cross-case reuse never leaks across tenants. `GRAPH_BACKEND=networkx` (CI's old value) is accepted as an alias of `sqlite`, and CI now sets `sqlite`.
10. **`pyyaml`** was declared as a runtime dependency. It was already locked through uvicorn's extras, so nothing new was installed.
11. **`@playwright/test` 1.63** was added as a frontend dev dependency. It runs on the installed Microsoft Edge (`channel: 'msedge'`), so no browser was downloaded.
12. **Steps 9 and 10 are one commit.** The workspace, hooks and list share one feature module and its public index; splitting them would have needed a throwaway intermediate state.
13. **Route-level UI tests** live in `src/app/cases-flow.test.tsx`: the feature-sliced lint rules forbid features importing `app/`.
14. **Case tabs** are Overview and Report only. Evidence, Graph, Claims, Timeline and Provenance are later sprints (DESIGN.md §9.7 to 9.8).
15. **The E2E checks presence, not exact values,** for stage and prediction. The offline golden test pins the exact values, because a live LLM can add evidence and move them.

## Issues found by the live E2E and fixed (`4fde000`)

1. **Double counting.** One LLM artifact counted both as a stage hint and through the claim it supports (0.42 + 0.42), which moved the case to S7. A hint whose artifacts all support a claim of the same stage is no longer counted again. Unit test added.
2. **Organisation "reuse".** "Organization TechNova Solutions Pvt Ltd also appears in 2 other case(s)" was raised as identifier reuse. Only phones, emails, URLs, domains, accounts and IPs raise that claim now.
3. **Truncated narrative input.** The narrative received the whole report JSON, which was truncated at 6,000 characters. It now gets a compact fact sheet, and rejections are logged by reason (never the text).
4. **Console 404s.** The report was requested before any run had succeeded, so the console showed 404s. It is now requested only after a succeeded run: zero console errors.
5. **Table header.** The cases table's sticky header sat inside a scroll wrapper and covered the first row. Fixed.

## TODOs

- **`vx-narrate` is too slow on this machine's OmniRoute setup** (a reasoning model, about 45 s). Point the combo at a fast non-reasoning model. The template narrative covers it meanwhile.
- **With the LLM on, a whole run takes 45 to 100 s**, over the reliability skill's 90 s live target because of the narrate call. Consider a 30 s narrate timeout (the skill's LLM figure) or narrating on demand.
- **LLM indicator reading.** The LLM labelled "salary isi UPI pe aayegi" (salary will arrive on this UPI) as a payment request. The quote exists, but the reading is doubtful. It stays INFERRED (one family) and cannot confirm on its own; consider a clearer indicator definition in the extraction prompt.
- **Current-stage confidence** can reach 1.00, because scores add up and are then clipped. Consider noisy-OR aggregation once calibration data exists.
- **Cases list:** the filter bar, bulk selection and owner column from the Stitch screen are not built.
- **Case tabs** for Evidence, Graph, Claims, Timeline and Provenance (Sprint 3), and report PDF export (Sprint 4).
- **Circuit breakers per external source** (reliability skill) are not implemented yet; only timeouts and fallbacks are.

## Verification

`/verify`, final run on the branch:
- **Backend:** ruff and ruff format clean; mypy strict clean (103 files); import-linter 3 contracts kept; **317 passed, 1 skipped** (opt-in real-Laya test).
- **Frontend:** ESLint (0 warnings), tsc and Prettier clean; **80 tests passed** (20 files); `pnpm build` clean.
- **E2E** (`just e2e`, headless Edge, scratch database, live OmniRoute): the last three runs passed with zero console errors (the first two failed and led to fixes 1 and 4 above). It signs in, creates the case, pastes the golden message, runs it, watches the timeline finish, and sees claims, stage, prediction and the report.

Screenshots (gitignored), `.playwright-mcp/sprint1/`:
- `cases-list-1280-{dark,light}.png`
- `new-case-1280-{dark,light}.png`
- `case-overview-1280-{dark,light}.png`
- `case-report-1280-light.png`

The scratch database is `sprint1-e2e.db` in the session scratchpad; the dev database was not touched.

## Next steps

1. **Open the PR:** https://github.com/amitwaghmare888/VajranexAI/pull/new/feat/sprint1-vertical-slice (base `main`).
2. **Tune OmniRoute:** make `vx-narrate` a fast, non-reasoning model, then rerun `just e2e` to see an LLM narrative pass the fact check.
3. **Sprint 2:** file evidence (WhatsApp export, screenshots with OCR, PDF, URL list, audio) through `storage_path`, the URL agent with threat intel and circuit breakers, and fitting Laya calibration on the dev split (with more free memory).
4. **Sprint 3:** Neo4j behind the existing `GraphStore` contract, and the Graph, Claims and Provenance tabs.
