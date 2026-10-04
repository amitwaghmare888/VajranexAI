# Session log: QA and refinement sweep

Branch `refine/qa-sweep`, from `main` at `8e1cec2`. `.env`, `legacy_kavach/` and `.agents/` were not touched. The task spec was the plan. Findings and their status: `docs/QA_AUDIT.md`.

## Phase 1: audit

- Scratch database `backend/var/qa/vx.db` (migrated; demo admin, investigator and a viewer with a generated password that was never printed). Backend on 8020 with `USE_FIXTURES=true`, LLM off, rules decisions. Production build served by `vite preview` on 4173. Headless Edge, on mains power.
- Trial messages were investigated through the API (a script in the session scratchpad, not committed) and every screen was walked in the browser: a scripted sweep of every route and case tab in dark and light at 1440 px, then 1280, 1920 and 900 px, recording console errors, failed requests and horizontal overflow; interactive flows for uploads, claims feedback, notifications, the watchlist, roles, auth, offline mode and failure paths.
- Failure paths were simulated with a stopped backend, an unmigrated database (`backend/var/qa-unmigrated`), a stub OpenAI-compatible gateway that answers after 40 s, threat intelligence pointed at a dead proxy, and a backend restart in the middle of a run.
- Result: 29 findings, P0 5, P1 7, P2 17. The audit was committed before any fix.

## Phase 2: fixes

One focused commit per finding (or pair of closely related findings), each with a test that fails without it; commit ids are in the audit's Status column. Pushed after the audit, after the five P0 fixes and at the end.

- **P0.** Hindi and English digital-arrest cues for the rules backend and pattern rules (QA-01); hosting IPs no longer count as cross-case links, consistent with campaign detection (QA-02); linked counts refreshed on every case a run links to (QA-03); a 401 that survives the silent refresh rechecks the session so the user lands on sign in, and 4xx answers are not retried (QA-04, QA-15); bare Telegram and shortener links extracted (QA-05).
- **P1.** Shared identifiers link to their profile (QA-06); a run that fails mid-step marks that step failed (QA-07); missing-table database errors answer 503 `database_not_migrated` (QA-08); the shell and stat cards shrink in a narrow window (QA-09); watchlist removal asks for confirmation (QA-10); the rules decision backend shows as active (QA-11); the command palette searches cases (QA-12).
- **P2.** Plurals and counts in copy (QA-13, QA-14), empty-file message (QA-16), watchlist value names (QA-17), sidebar name and tab titles (QA-18, QA-19), sentence-case health details (QA-20), empty graph action (QA-21), viewer evidence width (QA-22), API status rechecked on failure (QA-23), claim verdict in the list (QA-24), overview claims card (QA-26), balances not transactions (QA-27), defanged reuse claims (QA-28). QA-25 and QA-29 deferred with reasons in the audit.
- The graph's physics and pointer handling were not changed (only the Global graph page's empty state layout).

## Phase 3: verification

- Gates, each as its own command: backend ruff, format, mypy, import contracts, pytest (`USE_FIXTURES=true`) 553 passed, 2 skipped; frontend eslint, tsc, prettier, Vitest (2 workers) 206 passed, production build with the bundle check.
- Trial messages re-run on a fresh database (`backend/var/qa-verify`); results and after screenshots in the audit.
- **E2E: not run yet.** Before the E2E run the laptop was on battery at 14 % (BatteryStatus 1, discharging), and the session rules require mains power for E2E. All servers were stopped. To run: on mains power, a fresh migrated and seeded scratch database, the backend with `USE_FIXTURES=true`, a test build (`VITE_GRAPH_PROBE=1 pnpm build`) served by `vite preview`, then each spec once with `E2E_BASE_URL=http://localhost:4173`.

## Notes

- Windows PowerShell 5.1 split commit messages that contained double quotes into separate arguments; commits were written from a message file (`git commit -F`).
- A generated sign-up account and two scratch databases (`backend/var/qa*`, gitignored) hold only synthetic data.
