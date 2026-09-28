# Session log: run speed and live pipeline animation

Branch: `feat/pipeline-speed-live`, from `main` at `e91bd4d`. Nothing was merged, force-pushed or rewritten. `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched. The dev database `backend/var/vajranex.db` was opened read-only (`mode=ro`) for diagnosis only; tests and checks used scratch databases under `backend/var/`.

## 1. Diagnosis (read-only)

Case `VX-2026-0006` ("investment"), latest succeeded run `1736dd05`, one text evidence item containing one link. Run total 46.8 s, of which the `agents` node took 46.45 s; every other node took 15 to 31 ms. The narrative follow-up ran after the run finished and took 5.5 s (the LLM narrative was unavailable; the template stayed).

Tool runs of that run, in start order (durations from `started_at`/`finished_at`, meta as recorded; no keys, no evidence values):

| Start | Tool | Status | Duration | Meta |
|---|---|---|---|---|
| 16:02:04.516 | ingest | succeeded | 0.00 s | |
| 16:02:04.548 | scam_patterns | succeeded | 0.00 s | score 10, LEGITIMATE |
| 16:02:04.608 | identifier_extractor | succeeded | 0.00 s | 3 identifiers |
| 16:02:04.623 | decision_layer | succeeded | 0.04 s | backend rules, latency 18.9 ms |
| 16:02:04.683 | **llm_extraction** | succeeded | **45.05 s** | combo vx-extract, outcome **timeout**, attempts 0, latency 45 022 ms, llm_used false |
| 16:02:49.751 | url_heuristics | succeeded | 0.01 s | |
| 16:02:50.972 | threat_intel | succeeded | 0.01 s | virustotal url: not_found, latency 648 ms |
| 16:02:50.980 | threat_intel | succeeded | 0.00 s | safe_browsing url: ok, clean, latency 262 ms |
| 16:02:50.983 | threat_intel | succeeded | 0.00 s | urlhaus url: not_configured |
| 16:02:50.988 | threat_intel | succeeded | 0.00 s | ipqs_url url: ok, unknown, latency 737 ms |
| 16:02:50.992 | threat_intel | succeeded | 0.00 s | virustotal domain: not_found, latency 1 100 ms |
| 16:02:50.996 | threat_intel | succeeded | 0.00 s | urlhaus domain: not_configured |
| 16:02:51.031 | kg_writer … report_builder | succeeded | ≤ 0.03 s each | |
| 16:02:51.277 | narrative_writer | succeeded | 5.50 s | (follow-up, after the run) |

(`threat_intel` tool runs are recorded after the lookups answer, so their own duration is ~0; the lookups themselves ran in parallel between 16:02:49.76 and 16:02:50.97, 1.2 s, bounded by the slowest source, VirusTotal domain at 1.1 s.)

**Root cause.** The `llm_extraction` call hung until the single `LLM_TIMEOUT_SECONDS` (default 45 s) expired: the gateway never answered the first attempt (attempts 0). 45.0 of the 46.45 s are that one wait. The text agent awaited it before returning, and the URL agent only starts on found links after every agent has returned, so the 1.2 s of threat intelligence ran strictly after the 45 s wait instead of alongside it. Local work (patterns, identifiers, rules decisions, heuristics) took under 0.2 s in total. Two secondary issues make the worst case worse than 45 s: the timeout applied per HTTP attempt (a validation retry could double it), and extraction and narration shared one timeout although the narrative runs off the critical path.

## 2. Speed

Measured before changing code with a harness on a scratch database (`backend/var/pipe/bench.db`): a synthetic crypto message with one link (`bitprofit-india.xyz`), threat intelligence from the recorded fixtures, rules decisions, and a fake gateway that hangs forever (the diagnosed failure), answers after 1.5 s, or is off.

| Scenario | Before (`main`) | After |
|---|---|---|
| LLM hangs | 45.78 s total, agents 45.52 s | **12.33 s** total, agents 12.20 s |
| LLM answers in 1.5 s | 2.14 s, agents 1.89 s | 1.94 s, agents 1.70 s |
| Offline (no LLM) | 0.75 s, agents 0.49 s | **0.44 s**, agents 0.25 s |

What changed:

- **Separate deadlines.** `LLM_EXTRACT_TIMEOUT_SECONDS` (default 12) and `LLM_NARRATE_TIMEOUT_SECONDS` (default 20), documented in `.env.example`. `LLM_TIMEOUT_SECONDS` is now the fallback for either one when its own setting is unset (it is commented out in `.env.example`, so copies of the example get 12 and 20). The deadline now covers the whole `structured` call (waiting for a concurrency slot, every attempt, the JSON-mode fallback), not each HTTP attempt, so a validation retry can no longer double it.
- **Text agent.** The LLM extraction starts first, as a task, and runs while patterns, identifiers and the decision layer run. `TextAgent.start` returns the local part of the finding plus a `finish` function that waits for the LLM, records its artifacts and returns the full finding. `run` (used by the document agent) is `start` then `finish`.
- **Agents node.** Local analysis of every item first, then the links found are checked while the LLM calls are still in flight, then the LLM answers are recorded. The LLM never adds links, so the link checks do not depend on it. This removes the serial 45 s + 1.2 s: the node now takes max(LLM, threat intelligence), not the sum.
- **URL agent.** `check` asks every source about every link of the case in one round (URL and domain sources for all links at once, then AbuseIPDB for the distinct IPs from DNS answers) and writes nothing; `record` then writes the heuristics and answers link by link in the original order. Links from different evidence items share the one round.
- **Enrichment budget.** `AGENTS_ENRICHMENT_BUDGET_SECONDS` (default 14) is one deadline for all external calls of the agents node (`Enrichment` in `agents/base.py`). Each LLM call waits at most min(extraction timeout, time left); each threat-intelligence lookup at most the time left. A call still pending is cancelled. A lookup is then recorded with the new status `timeout` on its `threat_intel` tool run plus a limitation ("VirusTotal: timed out (the investigation's time budget for external checks ran out)."); a timed-out LLM call is recorded with outcome `timeout` on its `llm_extraction` tool run plus a limitation. Tasks nobody waited for (a node that failed) are cancelled when the node exits.
- **SQLite discipline.** No write happens while awaiting the network: every await in the node is preceded by a commit (progress events commit first, since the worker writes events on its own connection), threat-intelligence answers are all collected before anything is recorded, and the LLM task touches only its own cache connection in a thread.

Tests (`backend/tests/integration/orchestrator/test_pipeline_concurrency.py`):
- A fake LLM that hangs forever and ignores its own timeout: with a 0.3 s extraction timeout the agents step stays under 1.3 s, the tool run says `timeout`, the limitation is there, and the link results are kept.
- A live-mode VirusTotal that sleeps 30 s next to a Safe Browsing that answers: with a 0.5 s budget the agents step stays under 1.5 s, VirusTotal's tool runs say `timeout`, Safe Browsing's say `ok`, and the report lists the limitation.
- Identical to the sequential version: `tests/fixtures/pipeline/sequential_snapshot.json` was captured by running the new snapshot helper (`tests/pipeline_snapshot.py`) against `main` in a throw-away worktree (two texts, three links, one shared IP, an LLM reply with an organisation, a role and an indicator). The test runs the same inputs through the new pipeline and compares tool runs (in order, with meta), artifacts (grouped by tool run), claims (in order), graph edges and the report. Ids become stable labels, latencies and timestamps are dropped, and cited-artifact lists compare as sets (the report orders them by random UUID even in the sequential version). The only ordering difference found: the LLM's three artifacts are now written after the link checks; they stay under the same `llm_extraction` tool run, which keeps its position. Two runs of the new code give identical snapshots.
- `tests/unit/infra/test_llm.py`: one deadline covers every attempt, and the narrate combo has its own. `tests/unit/core/test_config_llm.py`: defaults and the fallback.

Decisions:
- **Budget 14 s.** It must exceed the 12 s extraction timeout, so a slow but working LLM is not cut by the budget, and it bounds threat intelligence (8 s per call plus the AbuseIPDB round), so the node stays under the 15 s target in the worst case.
- **The decision layer is not budgeted.** It is local by default (rules or Laya), and its optional LLM backend already falls back to rules on failure. Cutting it at the budget would need its own fallback path, and nothing in the diagnosis pointed at it.
- **Snapshot fixture instead of a sequential code path.** Keeping a sequential mode in production code only for a test would be dead weight; the snapshot is the literal output of the previous implementation.

## 3. Fine-grained progress

The agents node emits `progress` events on the existing stream (`node` = `agents`; the SSE event type is `progress` like every event), stored and replayed like the others:
- Before each evidence item: "Scanning text", "Scanning the chat", "Reading PDF", "Checking the link" or "Analysing telecom events", with `done`/`total` (items finished so far, items to analyse).
- "LLM extraction" when LLM calls are in flight; "Checking N links: VirusTotal, Google Safe Browsing, …" naming only the sources that can answer (enabled, and a key or fixtures; "local heuristics only" otherwise); "Waiting for LLM extraction" before the answers are recorded.
- Messages are fixed templates with counts and source names only: never identifiers, URLs, phone numbers or file names (they reach logs and the UI).

The final `classify_stage` event carries `stage: {current, reached}`, so the lifecycle track can fill before the report exists.

Storage: `investigation_events.data_json` (nullable JSON, migration `4e8a1c2b7d30`); `InvestigationEventOut` gains `done`, `total` and `stage` (typed `StageReached`), read from it. `Emit` takes an optional `data`; the pipeline gives each node a `state.progress` bound to its name and sends `state.event_data` with the node's final event. Status `progress` joins the event status literal. Progress events do not change the run's `current_node`.

Tests: the exact progress sequence for two texts with three links (fixed templates, so no link or number can appear), the stage payload, and an API test that `done`/`total`/`stage` are stored and replayed over SSE.

Commit: `d4411ef` (steps 2 and 3 together: the progress hooks live in the same agents-node code as the concurrency, so splitting them would have meant committing an intermediate state that was never tested).

## 4. Live pipeline view (case page)

- **Pipeline card** (`features/cases/components/live-pipeline.tsx`), full width at the top of Overview, replacing the two-column "Investigation run" checklist (`investigation-timeline.tsx` and its test were removed; their assertions live on in the route tests). Seven steps with lucide icons (ShieldCheck, Bot, Network, Scale, Layers, TrendingUp, FileText). Queued: hollow. Running: accent ring pulsing outwards (`animate-step-pulse`) and a dashed connector flowing towards the next step (`connector-flow` utility). Done: check (zoom-in 200 ms) and the measured duration. Failed: critical fill, X, and the message. The latest sub-progress message sits under the running step, with its count ("Scanning text (1/2)"). Status line: "Queued, waiting for a free worker", "Running · step 2 of 7", or the final "Investigation complete in 1.9 s"; an elapsed timer (whole seconds) while the run is going; the narrative follow-up line as before. Each step's state (and a done step's message) is screen-reader text.
- **State** is derived by a pure function, `lib/pipeline-state.ts` (`pipelineView(events)`): per-step state, message, duration, latest progress; the run's final event; the narrative event; the live stage.
- **Lifecycle track**: "Waiting for stage classification" until the `classify_stage` event arrives, then `LifecycleTrack animate` fills the reached stages in lifecycle order 120 ms apart and rings the current one last (`useStagger`, a timeout chain, no interval). The source of the track is this run's report, else the live stage, else the previous report (dimmed), else waiting; the track is keyed by source so a switch restarts the fill only when it should.
- **Report arrival**: claims, prediction and identifiers show "Appears with the report." until then and fade in (200 ms) when it arrives; the report narrative is shown under the pipeline and fades in place when the LLM narrative replaces the template.
- **Re-run**: while the latest run has no report of its own and has not failed, the previous report stays visible at 50% opacity, `aria-busy`, with an "Updating…" badge on the lifecycle card, until the new report (matched by `run_id`) replaces it. A failed run keeps showing the last successful report without the badge.
- **Skeleton only on first load**: the full-page skeleton is only for the case itself; the compact one only while the case's runs load for the first time, and never while the latest run is queued or running (a pending previous report no longer blocks the live view).
- **New case**: `useCreateInvestigatedCase` puts the created case (with its evidence count) and the queued run into the query cache before navigating, so the case page opens on the live pipeline without a loading state; the usual invalidation refreshes both in the background.
- **Motion**: CSS only (tw-animate-css was already installed; no motion library added). State changes use 200 ms with the DESIGN.md easing. Under `prefers-reduced-motion` the global rule stops the pulse and flow, and `useReducedMotion` (a `useSyncExternalStore` over `matchMedia`) makes the lifecycle fill instant.
- `pipeline.ts`: the last step's label is now "Report" (the dashboard's live list uses it too).

Route tests (`src/app/live-pipeline.test.tsx`, fake EventSource moved to `src/test/fake-event-source.ts` and shared with `cases-flow.test.tsx`):
1. A full sequence: steps, progress with counts, the running step and the next queued, progress replacing progress, the stage filling one stage at a time (fewer than all right after the event, all after), the report fading in (claims, prediction, narrative, "Investigation complete in 1.9 s", "Writing the narrative…"), then the narrative replacing the template in place and the stream closing.
2. Reduced motion: every reached stage is filled as soon as the stage event arrives.
3. A failed step: its message, the later steps still queued, the run's failure line, "No stage" and "No report" placeholders.
4. A re-run: the previous claim dimmed (`aria-busy`) with "Updating…", replaced by the new report after the run's final event.
5. New case lands on the live pipeline with the queued status even while the case and runs requests never answer.
