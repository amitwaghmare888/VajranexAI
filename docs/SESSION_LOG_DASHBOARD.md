# Session log: Dashboard Stitch parity

Branch: `feat/dashboard-stitch-parity`, from `main` at `e3ac52f`. Nothing was merged, force-pushed or rewritten. `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched. Reference: `docs/design/stitch_vajranex_ai_fraud_console/vajranex_ai_investigator_dashboard/screen.png` and `code.html`, used as a visual reference only (no Stitch HTML copied), plus `docs/DESIGN.md`.

After each step only ruff, mypy, import-linter, eslint, tsc and the affected tests ran. The full gates ran once at the end. No dev server ran before step 7.

## Per-step results

| Step | Result | Commit |
|---|---|---|
| 1. Backend | `GET /api/v1/dashboard/summary?range=7d\|30d\|90d` (default `30d`, anything else 422). Each KPI returns `value`, `previous` (the value at the period start), `delta` and `series`: the value at the end of each day, oldest first (every 3 days for 90d, so at most 30 points; the last point is `value`). The service runs one query per source (cases, runs, confirmed-claim counts grouped by run, MENTIONS edges, nodes for the top keys, evidence counts) and buckets in Python with pure "as of t" functions in `services/dashboard_kpis.py`. No per-day queries. The top 4 reused identifiers carry `key`, `type`, `safe_value` (phones masked, links defanged), `value` (as found, for copying) and `case_count`. The cache is keyed by workspace and range (10 s). `GET /api/v1/cases` gained `stage` and `entity` filters. Tests use a fake clock and check exact series for 30d, 7d and 90d, workspace isolation, the 422 and the case filters. | `bc774c5` |
| 2. KPI cards | `Sparkline` (inline SVG 80x24, curve segments with horizontal tangents so it never overshoots, dot on the last point, `role="img"` with "Trend over the last 30 days: from 18 to 24"). Card colours follow Stitch: open cases and confirmed claims green, high-risk orange, cross-case links accent. The delta line uses the card colour: "+6 vs prev period", "−2 vs prev period", "No change vs prev period". Tabular figures. The loading skeleton is unchanged. | `6d8a103`, `e872033` |
| 3. Stage chart | Fixed 112 px plot with three faint grid lines. Bars scale to the busiest stage (88 px); a zero count shows a 2 px stub. Other bars are surface 3 with a top edge; the busiest (earliest on a tie) is accent with `--chart-glow` (lighter in light theme), and its count, code and label are highlighted. Counts in mono above the bars. Bars grow on mount (200 ms, DESIGN.md easing; off under reduced motion). Each bar is a link to `/cases?stage=<id>` with a tooltip on hover and focus (count and share). Caption "Most cases are at S6 Account takeover". The Cases list now reads `?stage=` and `?entity=`, shows them as chips with "Clear filters", resets pagination when they change, and has a "No matching cases" empty state. | `6d8a103`, `8c2675b` |
| 4. Header range | Dropdown to the left of New case showing the real dates ("Aug 29, 2026 – Sep 28, 2026") with Last 7, 30 and 90 days. The choice is kept in `?range=` (replace, not push) and drives every card; the description names the period. The previous range's data stays on screen while the new one loads. | `6d8a103` |
| 5. Reused identifiers | "Top 4" label; rows with a type icon (phone, wallet for UPI or account, globe for domain, mail for email, link for URL, server for IP), the safe value in mono, a copy button (copies the full value, toast "Copied", error toast when the clipboard is refused), an "N cases" chip and View. There is no entity profile page on `main`, so View goes to `/cases?entity=<key>`. The empty state is unchanged. | `6d8a103` |
| 6. Notification bell | `main` has no notifications API, so the bell shows no badge. No count was invented. | no change |
| 7. Verify | Full gates green (see below). Seeded a scratch database `backend/var/dash/vx.db` with `scripts/seed_dashboard_demo.py`. Captured the Dashboard at 1440x900 in dark and light, compared it with the Stitch screen, fixed what differed and captured again. Zero console errors or warnings. All servers stopped. | `c9af461`, `e872033` |
| 8. Docs | `docs/DESIGN.md` 9.3 describes the built dashboard. This log. | this commit |

## Decisions

- **Delta semantics.** KPIs are stock values ("as of t"). The delta is the value now minus the value at the start of a period of the chosen length (`previous`), the same meaning the dashboard had before. Case status is not versioned, so "open cases" at a past time counts the cases created by then that are open now (as before).
- **High-risk and confirmed claims over time** use each case's latest succeeded run finished by time t. The current value now comes from the same function, so the last sparkline point always equals the value. Before, high-risk used `Case.risk_level`. The two agree whenever the case was set by a run.
- **As of now, not "all rows".** Rows stamped after the request time are not counted. The old integration test froze its fake clock before rows got real timestamps, so it now advances the clock by one second (commented).
- **Range scope.** KPIs cover the whole workspace over time. The stage chart and reused identifiers cover cases *active* (updated) in the period, so the range drives every card. Recent cases and live investigations stay unscoped (they are the latest items anyway). `total_cases` stays whole-workspace, so the "No cases yet" empty state keeps its meaning.
- **Delta colour.** DESIGN.md 9.3 said "delta coloured by meaning". The task asked for a fixed colour per card as in Stitch (green, orange, green, accent). I followed the task and updated DESIGN.md. The sign and the words carry the direction, so colour is never the only signal.
- **Copy value.** The copy button copies the identifier as found in the evidence (`KgNode.label`, e.g. "+91 98765 43210"). The investigator can already see the full value on the case page. The dashboard displays only the masked or defanged form.
- **Filter chip privacy.** The Cases filter chip shows the identifier masked or defanged (for example "Phone ••210"), not the raw key from the URL.
- **Seed script.** It takes the database URL as a required argument, so it cannot hit the default database, and it is not in `just seed`. It refuses to run until the demo accounts exist and is idempotent. Claims are backed by a clearly labelled seed tool run and artifact, so the provenance tables stay consistent. All values are invented.
- **Screenshots without exposing credentials.** The Playwright MCP sandbox can neither read files nor import modules. Screenshots came instead from a small Node Playwright script in the session scratchpad, which read the generated demo password from the environment. The password was never printed. Playwright's bundled Chromium is not installed, so it used the Edge channel, as the repo's E2E config does.

## Full gates

- `just lint`: ruff, ruff format, mypy (app), import-linter (3 contracts kept), eslint, tsc, prettier. All green.
- Backend `pytest --cov=app`: 468 passed, 2 skipped, coverage 95%, in a clean environment.
- Under `just test`, which loads `.env` into the environment, 5 tests fail: `test_url_agent::test_sources_that_cannot_answer_become_limitations`, `test_threat_intel::test_off_offline_and_missing_keys_answer_unknown`, `test_threat_intel::test_keys_travel_in_headers_or_bodies_never_in_urls`, `test_integrations_api::test_every_source_shows_its_status_and_never_a_key` and `test_config_llm::test_defaults_are_offline_with_the_rules_backend`. The same 5 fail on `main` with `.env` loaded (checked). They pick up real keys and flags from the environment and are unrelated to this branch. They are listed under next steps.
- Frontend: 29 files, 125 tests passed; `pnpm build` passed.

## Visual check

Scratch data: 12 synthetic cases across S1 to S8 (S6 busiest with 3), created 40 to 1 days ago, one closed, one run still running. One phone is shared by 5 cases, a UPI ID and a domain by 4 each, an email by 3.

Screenshots are in `.playwright-mcp/dashboard/` (gitignored, local only):
- `dashboard-dark-v1.png`, `dashboard-light-v1.png`, `dashboard-tooltip-v1.png`, `dashboard-7d-v1.png`: first capture.
- `dashboard-*-v2.png`: after fixing the seed.
- `dashboard-*-v3.png`: final, after the KPI fix.

Differences found and fixed:
1. **Seed.** The two oldest cases had no activity inside 30 days, so S2 and S6 tied (the earliest stage won, which is correct) and the email identifier dropped out. The seed now gives cases opened before the period recent activity.
2. **KPI delta wrap.** At 1440 px, "No change vs prev period" wrapped beside the sparkline. The delta now stays on one line and the sparkline narrows (min 40 px). Checked at 1280 px as well.
3. **Card padding.** Card padding, label size (12 px, 500), delta size (12 px, 500) and sparkline size (80x24) were aligned with Stitch during implementation.

Remaining differences from Stitch, with reasons:
- **Hairline under the page header.** DESIGN.md 5 requires it; Stitch omits it. DESIGN.md wins.
- **KPI numbers.** Stitch sets them in mono; ours are Inter with tabular figures, per DESIGN.md 3 (mono is for evidence and table columns).
- **Stage chart height.** Stitch's chart is taller because its card also stretches to the identifiers card at 1600 px. Ours uses a fixed 112 px plot, so bars do not jump with the card height.
- **Copy button.** It appears on row hover or focus (always on touch pointers). Stitch shows it on one row only, which reads as a hover state.
- **Notification badge.** Stitch shows "3"; there is no notifications API yet, so there is no badge.
- **Recent cases.** The "Owner" column and the Filter and Export CSV actions in the Stitch table are not in scope here. There is no owner field yet.
- **Sidebar label and footer name.** Stitch uses "OPERATIONS" and a full name; ours come from the existing shell and account data (out of scope).

## Changed files

Backend: `app/services/dashboard_kpis.py` (new), `app/services/dashboard_service.py`, `app/api/v1/dto/dashboard.py`, `app/api/v1/routers/dashboard.py`, `app/api/v1/routers/cases.py`, `app/repositories/cases.py`, `app/services/case_service.py`, `scripts/seed_dashboard_demo.py` (new), `tests/integration/dashboard/test_dashboard_series.py` (new), `tests/integration/dashboard/test_dashboard_api.py`.

Frontend: `features/dashboard/{api.ts,types.ts,index.ts,lib/range.ts,components/{sparkline,range-picker,kpi-row,stage-chart,reused-identifiers,dashboard-view}.tsx}`, `pages/{dashboard-page,cases-page}.tsx`, `features/cases/{api.ts,types.ts,index.ts}`, `shared/ui/stat-card.tsx` (+ test), `styles/{tokens,index}.css`, `shared/api/schema.d.ts` (generated), `app/{dashboard,cases-flow}.test.tsx`.

Docs: `docs/DESIGN.md`, `docs/SESSION_LOG_DASHBOARD.md`.

## Next steps

1. Open a PR from `feat/dashboard-stitch-parity` to `main` and merge it with a merge commit.
2. Make the 5 environment-sensitive threat-intel and config tests independent of `.env` (pin the relevant settings in the shared test settings, as F1 of Sprint 2 did for `USE_FIXTURES`).
3. When an entity profile page exists, point the identifier View link at it. When a notifications API exists, add the unread badge.
