# Session log: final features (Quick Check, workspace and security settings, printable report)

Branch `feat/final-features`, from `main` at `2e68f9c`. The task spec was the plan (no separate
approval). `.env`, `legacy_kavach/` and `.agents/` were not touched. Detection logic, the
corroboration engine, stage weights and the graph code were not changed (evaluation results stay
frozen): Quick Check calls the existing pipeline object as it is.

## What was built

### 1. Quick Check (`/quick-check`)

- `POST /api/v1/quick-check` (any signed-in role). It runs the same pipeline the investigation
  worker runs (`app.state.pipeline`: agents, corroboration, stage classifier, predictor, report
  builder) on a throwaway in-memory SQLite database. Before the run it copies in what an
  investigation reads from outside its own case: the workspace row (offline mode), the watchlist,
  and the workspace's MENTIONS edges with their nodes (cross-case reuse). Afterwards the database
  is dropped. So the check's case, evidence, tool runs, artifacts, claims, graph rows, watchlist
  matches and notifications never reach the main database. The watchlist is read and a match is
  shown (and becomes the usual watchlist claim), but no match row or notification is written.
- LLM and threat-intelligence calls are unchanged: they keep their SQLite cache and budgets in
  the main database (core rule 12), and offline mode is honoured because the copied workspace row
  carries it. The only row Quick Check writes is an audit entry: action `quick_check`, input kind
  and risk level, never the text.
- Limits: `QUICK_CHECK_RATE_LIMIT_ATTEMPTS` per `QUICK_CHECK_RATE_LIMIT_WINDOW_SECONDS` per user
  (default 10 per 60 s; 429 with Retry-After and "Too many Quick Checks. Try again in N seconds."),
  `QUICK_CHECK_MAX_CHARS` (default 4,000; a 20,000-character hard bound on the request body).
- When the whole input is one link (scheme optional, defanged forms accepted) it is checked as a
  `url` item, as a URL list would store it. Anything else is pasted text. The response masks
  phones and defangs links (`safe_label`) and drops artifact ids (they would point into the
  dropped database).
- Page: mobile-first. Counter, Check (Ctrl+Enter), three synthetic examples (Hinglish job fee,
  Hindi KYC alert, a defanged link). The verdict is in plain language and tinted by risk. Then a
  watchlist alert, Why (claims, status in words, independent sources, matched words, confidence
  bar), the lifecycle (now and the two likely next stages), identifiers, What to do (with 1930) and
  a collapsed About this check. States: empty hint, skeleton, rate-limit notice, error with Try
  again. Open as a case (not for viewers) reuses the New case flow: it creates the case, adds the
  text (or the URL item), queues the investigation and navigates to the case.

### 2. Settings: Workspace and Security

- Workspace: rename (admins; audited `update`), members table (name, email, role, joined, last
  active, access) for every member, role change and deactivate / reactivate for admins (audited
  `role_change`, `deactivate`, `reactivate`). Never their own account (422) and never leaving no
  active admin (service guard; only reachable if the caller lost the role mid-request, so it is
  tested at the service level). Deactivation revokes the member's refresh tokens. Their access
  token is refused on the next request, because `authenticate` already checks `is_active`. "Last
  active" is the newest refresh token issued to the member (sign-in or refresh). There are no
  email invitations (future scope), and the page says so.
- Security: change your own password (current required, sign-up policy, must differ). Guessing the
  current password counts against the sign-in rate limit. Every refresh token of the user is
  revoked, and `users.sessions_valid_after` (migration `9d2f6a1b4c70`) makes access tokens issued
  before the change invalid. So other sessions end at once, not when their 15-minute token
  expires. This session continues with new cookies. Audited `password_change`.
- Audit log for admins: the existing `GET /api/v1/workspace/audit-log` now returns
  `{items, next_cursor}` with `action` and `actor` filters and the actor's name and email. The UI
  shows time, member, action, target and IP, with action and member filters and Load older
  entries. It is read-only. Non-admins see a one-line notice.

### 3. Printable case report

- Download PDF on the Report tab opens `/cases/:id/report/print?print=1` in a new tab. The route
  is outside the app shell, forces the light theme, sets the document title (the PDF file name),
  and opens the print dialog once the data and fonts are ready. It works for viewers too.
- `@page` A4 with margin boxes: header "VAJRANEX AI · reference" and "Generated <time> by <user>",
  footer with the disclaimer and "Page n of m". Values are escaped CSS strings, never markup.
- Sections: case summary and risk, narrative, fraud lifecycle (S1 to S8: current, reached, two
  predicted next with reasons), every claim with status, severity, confidence, independent sources
  and MITRE IDs and its chain (tool, artifact id, excerpt with the match marked, evidence file
  name, full SHA-256), identifiers, recommended actions, evidence (name, kind, SHA-256, added),
  limitations. Table rows never split, table headers repeat on each page, and headings never end
  a page.

## Decisions

- **Isolation by a scratch database, not a rolled-back transaction.** A rolled-back
  transaction on the main SQLite file would hold its write lock for the whole check, LLM calls
  included, and block running investigations. The pipeline commits after every node, which
  rules out a single transaction anyway. The in-memory copy runs the pipeline unchanged.
  Ceiling: it copies every MENTIONS edge of the workspace (marked `ponytail:` in
  `repositories/scratch.py`); filter by the text's identifiers if workspaces grow very large.
- **Same answer as a case.** `test_quick_check_matches_an_investigation_of_the_same_text` runs a
  Quick Check and then a real investigation of the same text over HTTP. It compares risk,
  rationale, stage, both predictions, every claim (statement, status, severity, confidence,
  stage, sources, support), identifiers, actions and limitations, for the golden Hinglish job
  message, the golden phishing message and a lone defanged link. A second module repeats the
  comparison for a flagged link with threat-intelligence fixtures on.
- **The audit entry keeps the input kind and risk level.** The text, any hash of it and its
  identifiers stay out (a hash would let someone confirm a guessed message).
- **Last active from refresh tokens.** There is no activity column. The newest issued refresh
  token covers sign-ins and the refreshes an open session makes, so no migration was needed for
  it.
- **Sessions issued in the same second as a password change survive it.** JWT `iat` has whole
  seconds. They still lose their refresh token, so they end within one access-token lifetime.
- **The audit-log response changed shape** (a list became `{items, next_cursor}`). The frontend
  never used the old shape, and the two backend tests that read it were updated.
- **No language control on Quick Check** (DESIGN.md 9.9 had one): the pipeline reads English,
  Hinglish and Hindi without being told. DESIGN.md now describes the built page.
- **Print header and footer use `@page` margin boxes** (Chromium 131+, so current Edge and
  Chrome). Browsers without margin boxes print the sections without the running header. The
  first page always carries the case, reference, time and user in the document itself.
- **The print-view golden fixture** (`frontend/src/test/fixtures/golden-fake-job.json`) is the
  real offline pipeline's output for the golden fake-job case (with its prior case), captured
  over the API with a small script kept outside the repository. Re-capture it if the report or
  claims schema changes.
- **The coming-soon button is gone**: nothing used it any more. The routes test
  (`app/built-pages.test.tsx`, renamed from `placeholder-pages.test.tsx`) renders the three
  former placeholders. It also scans every non-test `.tsx` source for "not available yet".

## Tests added

- Backend: `tests/integration/quick_check/` (the comparison for three inputs and once more with
  TI fixtures; nothing stored but the audit entry, checked by row counts of every table; reuse
  and watchlist read-only; viewer; defanging; offline mode; size limits; 401; the per-user rate
  limit with Retry-After), `tests/unit/services/test_quick_check_input.py`,
  `tests/integration/workspace/test_members_api.py` (list, rename, a role change applies at once,
  deactivation ends sessions and blocks sign-in, reactivation, own and foreign members, the
  last-admin guard, audit paging and filters), `tests/integration/auth/test_password_change.py`
  (the other session refused at once, refresh refused, old password refused, policy, same
  password, guess limit, 401).
- Frontend: `app/quick-check.test.tsx` (7), `app/settings-workspace.test.tsx` (5),
  `app/print-report.test.tsx` (3: every section of the golden case, light theme, A4 rules, header
  and footer text, full SHA-256 values, the print dialog once, the Download PDF link for a
  viewer), `app/built-pages.test.tsx` (the former placeholder test, now 6).
- E2E: `e2e/final-features.e2e.ts`, one check per feature (see below).

## Gates (each its own command)

- Backend: ruff, ruff format, mypy (`app`, `eval`: 182 files), import contracts 4 kept; pytest
  with `USE_FIXTURES=true`: 627 passed, 2 skipped (real Laya, Tesseract), exit 0, read from the
  JUnit report (`main` had 597 passed).
- Frontend: eslint, tsc, prettier; Vitest with at most 2 workers and the JSON reporter: 46 files,
  232 tests, all passed, none skipped or todo, exit 0, about 4 minutes (`main` had 43 files and
  214 tests). After that run one test fixture got a type fix (a stage id). That file re-ran 7 of
  7 and `tsc` passed. Production build with the bundle check: exit 0, "36 files, no test-only
  code".

## Browser checks

The first attempt was postponed: the laptop was on battery (28% falling to 16%). They ran in a
follow-up session on mains power, with little free memory (about 240 MB available, paging to a
24 GB page file), which slowed nothing that the checks measure.

- Scratch database `backend/var/final/vx.db` (migrated; demo admin and investigator with
  generated passwords that were never printed). Backend on 8020 with `USE_FIXTURES=true`, LLM
  off, rules decisions, SQLite graph. Production build served by `vite preview` on 4173.
  Headless Edge.
- `e2e/final-features.e2e.ts`, first run: 2 of 3 passed. The print check failed in the spec
  itself: `getByRole('heading', { name: 'Evidence' })` also matched "Claims and evidence
  chains" (a substring match). The headings are now matched exactly.
- The screenshots showed one defect: the printed summary said "Evidence 1 items". It now uses
  the shared `plural` helper, and `app/print-report.test.tsx` checks "1 item" for the golden
  case (it failed before the fix).
- Final run, after the rebuild: 3 of 3 passed, exit 0 (read from the JSON report). Quick Check
  answered in 0.4 s. The PDF has 4 A4 pages (595.92 × 842.88 pt).
- Screenshots in `.playwright-mcp/final-features/` (gitignored): Quick Check dark and light at
  1440 and 390 px, Settings Workspace and Security dark and light at 1440 px, the Report tab and
  the print view, and `case-report.pdf`. Zero console errors. No sideways scroll at 390 px. In
  full-page shots the sidebar background ends at the viewport height; it is sticky, so in a
  window it always fills the screen.
- A screenshot pass right after the e2e run met the sign-in rate limit (5 per 60 s per
  account, a 429 as designed). It re-ran after the window passed.
- Both servers were stopped and ports 8020 and 4173 confirmed free.
- Gates after the fix, each its own command: backend ruff, ruff format, mypy (182 files), import
  contracts 4 kept, pytest with `USE_FIXTURES=true` 627 passed and 2 skipped, exit 0 (JUnit);
  frontend eslint, tsc, prettier, Vitest with 2 workers 46 files and 232 tests all passed, exit
  0 (JSON), production build with the bundle check.

## Changed files

Backend: `app/services/{quick_check_service,workspace_service}.py` (new),
`app/repositories/scratch.py` (new), `app/api/v1/{dto,routers}/quick_check.py` (new),
`app/api/v1/dto/{auth,workspace}.py`, `app/api/v1/routers/{auth,workspace}.py`,
`app/api/v1/__init__.py`, `app/api/deps.py`, `app/main.py`, `app/core/config.py`,
`app/infra/database.py`, `app/repositories/{audit_log,models,refresh_tokens,users,watchlist}.py`,
`app/services/{audit_service,auth_service,token_service}.py`,
`alembic/versions/20261025_9d2f6a1b4c70_user_sessions_valid_after.py` (new), and the tests above.

Frontend: `features/quick-check/` (new), `pages/quick-check-page.tsx`,
`features/settings/{api,types,index}.ts` and `components/{workspace-section,workspace-name-card,
members-table,security-section,audit-log-section}.tsx` (new), `features/auth/{api,schemas,index}.ts`
and `components/change-password-form.tsx` (new), `pages/settings-page.tsx`,
`features/cases/components/{print-report,print-report-sections,print-claims}.tsx`,
`features/cases/lib/print-page.ts` and `hooks/use-light-theme.ts` (new),
`features/cases/{components/case-workspace.tsx,index.ts}`, `pages/case-report-print-page.tsx`
(new), `app/routes.tsx`, `styles/index.css`, `shared/api/schema.d.ts` (generated),
`shared/ui/coming-soon-button.tsx` (deleted), and the tests and `e2e/` files above.

Docs: `docs/ARCHITECTURE.md` (final features section), `docs/DESIGN.md` (9.9, 9.9a, 9.12), this
log.

## Next steps

1. Merge the PR into `main` with a merge commit.
