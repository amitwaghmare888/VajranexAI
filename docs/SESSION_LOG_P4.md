# Session log: brand mark and P4 (LLM client and decision layer)

Date: 2026-09-26. Autonomous session. Two stacked branches, both pushed; nothing was merged, force-pushed or rewritten, and `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched.

| Branch | Based on | Contents |
|---|---|---|
| `chore/brand-mark` | `main` at `d3de97a` (up to date with `origin/main`) | Part A: vajra mark component, favicon, brand guide |
| `feat/llm-decision-layer` | `chore/brand-mark` | Part B: settings, response cache, OmniRoute client, decision layer, readiness checks, docs |

## Part A: brand mark (`chore/brand-mark`)

| Step | Result | Commit |
|---|---|---|
| Master | `docs/brand/vajra-mark.svg` committed unchanged, including its content-credentials `<metadata>` block (LF, byte-identical). | `b8349e4` |
| A1 | `shared/ui/logo-mark.tsx`: inline SVG with props `size` (default 32), `label` (default "VAJRANEX AI") and `decorative`. Gradient ids come from `useId`, stripped to `[A-Za-z0-9_-]`. At 20px and below it renders a simplified variant: no facet lines, no hairline edge, a thicker girdle and a larger core. 4 Vitest tests: full variant, simple variant, unique ids across two marks (every `url(#id)` resolves inside its own SVG), decorative mode. | `36d599f` |
| A2 | The "V" square is replaced in the sidebar header (28px, expanded and 56px rail), the auth brand mark (sign in and sign up, both panels, 32px) and the session skeleton header. A frontend search found no other occurrence. | `f7b975c` |
| A3 | `public/favicon.svg` is the simplified mark with no metadata; `index.html` has `sizes="any"` on the icon link and `theme-color` `#0B0D10`. `docs/brand/README.md` covers the mark, meaning, colours, sizes (minimum 16px), clear space (25%) and do-nots. A follow-up gave the favicon an intrinsic 64×64 size. | `f7b975c`, `327719d` |
| A4 | `/verify` green (backend 168 tests; frontend 69 tests, lint, types, Prettier). Playwright at 1280px against a scratch database: sign-in and dashboard sidebar (expanded and collapsed) in dark and light. The mark measures 28×28 in the sidebar, centred in the 48px header and the 56px rail (x 14 to 42); 32×32 on the auth panel. Zero console errors or warnings. Pushed. | `327719d` |

Screenshots (gitignored): `.playwright-mcp/brand/`:
- `sign-in-1280-{dark,light}.png`
- `sidebar-{expanded,collapsed}-1280-{dark,light}.png`
- `mark-closeup-32.png`

## Part B: P4 (`feat/llm-decision-layer`)

| Step | Result | Commit |
|---|---|---|
| B1 | Settings `LLM_ENABLED` (false), `LLM_BASE_URL`, `LLM_API_KEY` (SecretStr), `LLM_EXTRACT_COMBO`, `LLM_NARRATE_COMBO`, `LLM_TIMEOUT_SECONDS` (45), `LLM_MAX_CONCURRENCY` (3), `DECIDE_BACKEND` (`laya`, `rules` or `llm`; default `rules`), `LAYA_CHECKPOINT`, `LAYA_REVISION` (pinned commit), `LAYA_DEVICE` (cpu). All are documented in `.env.example`. A test checks that the file matches the defaults. | `9aa545c` |
| B2 | Alembic migration `9cac4d5c030a` adds `llm_cache` (`key` SHA-256 PK, `namespace`, `value` JSON, `created_at`). Adds `LlmCacheRepository` and `infra/cache.py` (`cache_key`, `ResponseCache`; errors become misses). The migration test covers the new table. | `61eaa1f` |
| B3 | `infra/llm.py`, `llm_prompt.py`, `llm_probe.py` (details under Decisions). 22 tests with `httpx2.MockTransport`: success, invalid JSON then retry, still invalid, timeout, gateway error, disabled, cache hit, cache stores masked values only, PII never reaches the transport, JSON-mode rejection fallback, narrate combo, concurrency cap, plus prompt and probe tests. Pushed. | `76239f0` |
| B4 | `decide/types.py`, `base.py`, `questions.py`, `calibration.py`, `chunking.py`. | `e3d80cf` |
| B5 | `decide/backends/rules_backend.py` (+ `rules_patterns.py`), `llm_backend.py`, `laya_backend.py`; `decide/service.py` with `create_decision_service`. `laya==0.3.20` is in the optional uv group `ml`. | `cca80c5`, `0481650` |
| B6 | Rules golden tests on 12 messages (7 scam, 5 benign; English, Hinglish, Hindi), plus determinism and negation tests. Also: calibration maths (10 tests), chunking and merging, service fallback (backend raises, incomplete answers), caching, masking of the state, the factory with Laya unavailable, the Laya backend with a fake agent, the LLM backend over a fake gateway, and an opt-in real-Laya test (`LAYA_INTEGRATION=1`). Pushed. | `e3d80cf`, `cca80c5` |
| B7 | `/health/ready` gains optional `llm_gateway` and `decision_model` checks (`ok`, `disabled` or `unavailable`; marked `"optional": true`; never a 503). The lifespan builds the cache, client, probe and decision service. Settings > System health shows human labels, an Optional tag, the status as text plus a dot, and the backend's detail. Backend and Vitest tests. | `02aba2a` |
| B8 | Live OmniRoute smoke script (`scripts/llm_smoke.py`) and live measurements (below). Laya: `ml` group installed and the real-model test run (below). Pushed. | `8ff2156` |
| B9 | ARCHITECTURE.md (LLM client, cache, decision layer, readiness, brand mark, health panel); ADR 0001 pinned versions; README "Enable Laya and OmniRoute". | `196af68` |
| B10 | `/verify` green; this log. | see the final commit |

## Measurements

### OmniRoute (live, `LLM_ENABLED=true` from `.env`; synthetic text, fake identifiers)
| Call | Answered by | Latency | Tokens (prompt/completion) | JSON valid first time | Cache |
|---|---|---|---|---|---|
| `vx-extract`, Hinglish KYC scam extraction | `gemini-3.1-flash-lite` | 11.2 s | 488 / 81 | yes | miss |
| same call repeated | (cache) | 10 ms | none | n/a | **hit** |
| `vx-narrate`, 2-sentence case summary | `gemini-3-flash-preview` | 4.9 s | 269 / 469 | yes | miss |

- The masked callback number and UPI ID came back restored in the extraction (`9876500000`, `fakeverify@okaxis`, both fake).
- The narrate completion count (469 tokens for two sentences) suggests the model spends reasoning tokens. Worth watching for quota.
- Readiness probe (`GET /v1/models`): 2.5 s on a cold gateway, 36 to 53 ms warm, and 0.02 ms when served from the 60 s cache.

### Laya (CPU, `DECIDE_BACKEND=laya` as a process variable only)
**Not measured: the model could not be loaded on this machine because it ran out of memory.** Load time, per-message CPU latency and the three sample answers are still open (see TODOs).

- **ML install.** `uv sync --group ml` took about 40 minutes, almost all of it the torch download. It installed laya 0.3.20, torch 2.14.0+cpu and transformers 5.17.0. Default installs are unaffected (`uv export` without the group lists no torch or laya).
- **Attempt 1.** The checkpoint download through hf-xet stalled at 67 MB of the weights file for over 10 minutes. I stopped it.
- **Attempt 2** (`HF_HUB_DISABLE_XET=1`, a plain resumable HTTP download).
  - The whole checkpoint (about 790 MB with the tokenizer) downloaded in about 6 minutes.
  - `laya.Agent` then failed while parsing the 34 MB `tokenizer.json`, with `MemoryError`.
  - The machine has 7.7 GB of RAM; free physical memory was about 0 GB and free commit memory 1.2 GB, taken by Docker/WSL (2.2 GB), IDEs and browsers that were already running.
  - The failure path worked as designed: `load_laya_backend` raised `LayaUnavailable("could not load convaiinnovations/laya-multilingual (MemoryError)")`. `create_decision_service` turns that into a rules-backed service, and readiness would report `decision_model: unavailable` with that reason.
- **Attempt 3 was not run on purpose.** Only 1.4 GB of commit memory was free. Loading again would push Windows to its commit limit a second time, which can make the user's open applications fail. The checkpoint is now cached at the pinned revision, so a rerun only needs the load:
  ```powershell
  $env:LAYA_INTEGRATION = "1"; $env:DECIDE_BACKEND = "laya"; uv --directory backend run --group ml pytest -s tests/integration/decide
  ```
  Run it with about 2 GB free (close Docker Desktop and other IDEs); it prints load time, per-message latency and the answers for the three samples.

## Decisions made on your behalf

1. **No `openai` SDK.**
   - The permission policy blocked adding the `openai` package.
   - The client calls OmniRoute's OpenAI-compatible `/chat/completions` directly with `httpx2`, which was already locked as a dev dependency and is the HTTP library `openai` 3.x itself uses. `httpx2` and `anyio` moved to runtime dependencies; no new package was installed for Part B's core.
2. **`structured()` returns `LlmResult`** (`value`: the validated model or None, and `meta`: call metadata), so metadata is safe under concurrency. `result.value` is exactly the "model or None" of the spec.
3. **JSON reliability.**
   - Every call sends `response_format={"type": "json_object"}` and also puts the schema and a JSON-only rule in the system prompt.
   - A 400 that mentions `response_format` or JSON switches that combo to prompt-only JSON for the rest of the process.
   - The single retry shows the model its invalid reply and the first validation error.
4. **The cache holds masked data only.**
   - Keys use the PII-masked, truncated text; values are the masked answer; identifiers are restored after reading.
   - So the table is global rather than per workspace. Two texts that differ only in identifiers share an entry and each gets its own identifiers back (tested).
5. **Laya revision pinning.**
   - `laya.Agent` (0.3.20, read from its source) has no revision argument.
   - The backend calls `huggingface_hub.snapshot_download(checkpoint, revision=LAYA_REVISION, allow_patterns=[the 4 checkpoint files])` and passes the local directory to `laya.Agent`.
   - Pinned revision: `e4e9ddf21a7b1903b7acffd8814ad4307bf63a67` (HF `lastModified` 2026-09-24).
6. **Laya context budget** is `max_len - head_max_len - 16` = 752 tokens, counted with the checkpoint's own tokenizer, rather than the skill's "about 800": `laya` gives the question head a fixed 256 tokens of the 1024. Chunks overlap by 10%.
7. **Chunk merging for the score question** takes the chunk with the highest expected level (the skill defines noul and choice merging only). One manipulative chunk is enough, as for nouls.
8. **Rules backend.**
   - Hand-set cue weights (documented as starting points, to be tuned on the dev split) combined with noisy-OR.
   - Derived scores (fraud, stage, intensity) use only evidence above the prior. Otherwise nine unmatched indicators added a false baseline of about 0.15.
   - A bare "OTP" mention weighs 0.15, so genuine bank OTP alerts ("do not share it") stay benign.
   - Negation is checked inside and just before a match.
9. **Question wording.** `threatens_consequence` read "if the recipient does not comply", a negation, which the skill forbids. It now reads "unless the recipient complies"; a test enforces no " not " in nouls.
10. **State construction.** Masked text plus entity types, keeping only known `EntityType` names, so free text cannot ride along as a "type".
11. **Readiness.**
    - `decision_model` is `disabled` for the rules backend. It is `unavailable` (with the reason) when Laya could not load or the LLM gateway is down; the rules backend answers in both cases.
    - The probe timeout is 5 s instead of 3 s because a cold OmniRoute took 2.5 s to list models.
12. **Test isolation.** The shared `settings` fixture pins `llm_enabled=False` and `decide_backend="rules"`, because the real `.env` has `LLM_ENABLED=true`.
13. **Brand mark.**
    - The size is set inline because the sidebar menu button forces `size-4` on descendant SVGs.
    - The simplified variant also drops the hairline edge and thickens the girdle and core for legibility at 16px.
    - A `decorative` prop hides the mark from screen readers where the product name is already next to it.

## TODOs and known limits

- **Laya not measured on this machine** (out of memory, see Measurements). Rerun the integration test with about 2 GB free and add load time, CPU latency and the three answers to ADR 0001.
- **Calibration not fitted.** `decide/calibration.json` does not exist yet, so the identity applies. Fit per-question bias and temperature on the dev split (Sprint 2), and record ECE and Brier.
- **tool_runs logging.** `LlmCallMeta` and `DecisionResult` carry model, latency, tokens, cache hit and fallback, and are logged. Writing them to `tool_runs` happens when the first agent uses them (Sprint 1 text agent).
- **Rules weights** are untuned starting points.
- **Linux `ml` installs** resolve the default PyPI torch, which pulls CUDA wheels (several GB). A CPU-only index for Linux could be configured in `[tool.uv]` if teammates need it. Windows gets the CPU build (`2.14.0+cpu`).
- **Hugging Face** warns about unauthenticated downloads. Setting `HF_TOKEN` in the environment speeds up the first download.
- **The TypeSafe Jev backend** (optional, needs a key) is not implemented.

## Verification

`/verify`, final run on `feat/llm-decision-layer`:
- **Backend:** ruff and ruff format clean; mypy strict clean (78 files); import-linter 3 contracts kept; **256 passed, 1 skipped** (the opt-in real-Laya test). Part A ended at 168 tests.
- **Frontend:** ESLint (0 warnings), tsc and Prettier clean; **72 tests passed** (19 files); `pnpm build` clean with no chunk-size warning.
- **Secrets:** `.env` was never opened, printed or committed. The smoke script prints only `key_set=True`.

Screenshots (gitignored): `.playwright-mcp/p4/settings-health-1280-{dark,light}.png`, taken against a live backend with the gateway up. They show Provenance database Operational, LLM gateway (OmniRoute) Optional and Operational, and Decision model Optional and Off (rules). Zero console errors or warnings.

## Next steps

1. **Merge `chore/brand-mark` first**, with a merge commit: https://github.com/amitwaghmare888/VajranexAI/pull/new/chore/brand-mark (base `main`).
2. **Then merge `feat/llm-decision-layer`:** https://github.com/amitwaghmare888/VajranexAI/pull/new/feat/llm-decision-layer.
   - Open it against `main` once the first PR is merged; it will then show only the Part B commits.
   - Alternatively, open it now against `chore/brand-mark` and retarget it to `main` after the first merge.
3. **Enable Laya per machine** with `uv --directory backend sync --group ml` and `DECIDE_BACKEND=laya` in `.env`. The checkpoint is already in this machine's Hugging Face cache.
4. **Sprint 1:** the text agent calls `LlmClient.structured` for extraction (`vx-extract`) and `DecisionService.decide` for indicators and stage hints, and writes both to `tool_runs` and `artifacts`.
