# Session log: QA and refinement sweep

Branch `refine/qa-sweep`, from `main` at `8e1cec2`. `.env`, `legacy_kavach/` and `.agents/` were not touched. The task spec was the plan. Findings and their status: `docs/QA_AUDIT.md`.

## Phase 1: audit

- Scratch database `backend/var/qa/vx.db` (migrated; demo admin, investigator and a viewer with a generated password that was never printed). Backend on 8020 with `USE_FIXTURES=true`, LLM off, rules decisions. Production build served by `vite preview` on 4173. Headless Edge, on mains power.
- Trial messages were investigated through the API (a script in the session scratchpad, not committed) and every screen was walked in the browser: a scripted sweep of every route and case tab in dark and light at 1440 px, then 1280, 1920 and 900 px, recording console errors, failed requests and horizontal overflow; interactive flows for uploads, claims feedback, notifications, the watchlist, roles, auth, offline mode and failure paths.
- Failure paths were simulated with a stopped backend, an unmigrated database (`backend/var/qa-unmigrated`), a stub OpenAI-compatible gateway that answers after 40 s, threat intelligence pointed at a dead proxy, and a backend restart in the middle of a run.
- Result: 29 findings, P0 5, P1 7, P2 17. The audit was committed before any fix.
