# QA audit: refinement sweep

Branch `refine/qa-sweep`, from `main` at `8e1cec2`. Feedback from the project guide: "The project is good; refine the existing features and make sure everything works smoothly and correctly." Scope: fixes, polish and missing states for what exists; no new features.

## Setup

- Backend on a fresh scratch database (`backend/var/qa/vx.db`, migrated, seeded with the demo admin and investigator plus a viewer, generated password never printed), port 8020, `USE_FIXTURES=true`, threat intelligence on (recorded fixtures), LLM off, rules decision backend, SQLite graph.
- Frontend production build (`pnpm build`, bundle check passed) served by `vite preview` on port 4173, headless Edge.
- 1440x900 in dark and light; also 1280, 1920 and a 900 px window. Investigator, admin (a new sign-up workspace, for the empty states) and viewer.
- OCR: Tesseract is not installed on this laptop, so screenshots are stored but not read (shown as "OCR unavailable"; health reports it). Not a defect.
- Screenshots are under `.playwright-mcp/qa/before/` (gitignored, local evidence).

## Trial messages

All synthetic. Created and investigated through the API, then checked in the UI. The TechNova phone was added to the watchlist after T1, before T2.

| Case | Risk | Stage | Next | Result |
|---|---|---|---|---|
| T1 Hinglish fake job (TechNova) | Critical | S7 (S2, S3 reached) | S8 0.81, S6 0.12 | Correct: malicious link confirmed (fixture), payment request, UPI, phone, domain. |
| T2 TechNova joining fee, same phone and UPI | High | S7 | S8 0.82 | Correct: watchlist match claim, notification, 3 shared identifiers, campaign "TechNova Solutions Pvt Ltd" with T1. But T1 still shows Linked 0 (QA-03). |
| T3 SBI KYC SMS with a lookalike link | Critical | S5 (S3, S4 reached) | S7 0.78 | Lookalike and malicious link confirmed. Wrongly linked to both TechNova cases through a shared hosting IP (QA-02). |
| T4 CBI digital arrest (Hindi, Devanagari) | High | none | none | Wrong: no stage, no impersonation or threat claim (QA-01). |
| T5 Task scam (YouTube likes, Telegram, prepaid task) | High | S7 (S2) | S8 0.82 | The Telegram link `t.me/earnwithlikes` is not extracted (QA-05). |
| T6 Crypto investment scam | High | S7 (S1) | S8 0.70 | Correct. |
| G1 Interview invite, "no fee" | Low | none | none | Correct (one context claim naming Naukri). |
| G2 Bank debit alert | Low | none | none | Correct risk; the balance is listed as a transaction (QA-27). |
| G3 Family chat (Hinglish) | Low | none | none | Correct, no claims. |

No genuine message joined a campaign. A mixed upload case (WhatsApp export, PDF offer letter, SMS screenshot, plus rejected `.exe`, 21 MB and empty files and a duplicate) reached Critical at S7 with the malicious link confirmed by two sources (VirusTotal and IPQualityScore).

## Findings

Severity: P0 broken or wrong result, P1 confusing or ugly, P2 minor polish. Status is filled in after the fixes.

| ID | Sev | Screen | Steps to reproduce | Expected | Actual | Screenshot | Status |
|---|---|---|---|---|---|---|---|
| QA-01 | P0 | Case overview | Investigate the Hindi digital-arrest message (T4: "मुंबई साइबर क्राइम ब्रांच से इंस्पेक्टर ... डिजिटल अरेस्ट ... किसी को मत बताइए ... 50000 रुपये UPI ... पर भेजिए") | Impersonation (S5) reached with authority and threat signals; payment stage considered | Risk High but "No fraud stage reached", no prediction, only two inferred claims. The Hindi cues of the rules backend miss इंस्पेक्टर, क्राइम ब्रांच, अरेस्ट, and the single 0.81 payment claim scores 0.49, under the 0.5 stage threshold | `before/dark-1440-t4-overview.png` | open |
| QA-02 | P0 | Case claims, cases list, dashboard, case graph | Investigate T1 (TechNova) and T3 (SBI KYC); both domains resolve to the same hosting IP | Unrelated scams stay unlinked; campaigns already treat IPs as weak links (`campaigns/config.yaml`: "shared hosting links unrelated sites") | T3 claims "IP 203.0.113.45 also appears in 2 other case(s)", Linked 2, the IP is the top "most reused identifier" on the dashboard, and the TechNova case graph pulls in the SBI case | `before/dark-1440-dashboard.png`, `before/dark-1440-t2-graph.png` | open |
| QA-03 | P0 | Cases list | Investigate T1, then T2 sharing its phone, UPI ID and domain | Both cases show Linked 1 (and more as cases are added) | T1 stays at Linked 0; only the case being investigated gets its count (`report_node.py`) | `before/light-1440-cases.png` | open |
| QA-04 | P0 | Any page | Sign in, then lose the session (refresh token gone or expired, e.g. signed out in another tab), then click Watchlist | Sent to sign in, back to the page afterwards | "The watchlist could not be loaded" with Retry; every query repeats its 401; the user is stuck until a manual reload | `before/flows/mid-session-expiry.png` | open |
| QA-05 | P0 | Case identifiers | Investigate the task scam (T5) with "Join our Telegram group t.me/earnwithlikes" | The Telegram link is an identifier and is checked | No URL found. The bare-domain pattern only knows 16 TLDs; `.me` (t.me) and `.ly` (bit.ly) are missing | `before/dark-1440-t5-overview.png` | open |
| QA-06 | P1 | Case overview, report | Open T2 and look at "Identifiers found" | Linked identifiers lead to the other cases | "also in 1 other case(s)" is plain text; from a case, the linked cases and the campaign are reachable only through the Graph tab | `before/dark-1440-t2-overview.png` | open |
| QA-07 | P1 | Case overview | Start a run against a slow LLM, restart the backend mid-run, open the case | The interrupted step shows as stopped | Run marked failed ("Interrupted by a server restart"), but "Specialist agents" still shows as running with the animated connector and "Waiting for LLM extraction" | `before/dark-1440-stalled-1500.png` | open |
| QA-08 | P1 | Sign in | Start the backend on a database that was never migrated, then sign in | A message saying the database is not ready and to run the migrations | Toast "An unexpected error occurred" (HTTP 500); only `/health/ready` says "database not migrated" | `before/dark-1440-unmigrated-sign-in.png` | open |
| QA-09 | P1 | Dashboard, Cases, Watchlist | Use a 900 px wide window with the sidebar open | Content fits; wide tables scroll inside their card | The whole page scrolls sideways (1010 to 1145 px wide); the top bar runs off screen | `before/widths/dark-900-dashboard.png`, `before/widths/dark-900-cases.png` | open |
| QA-10 | P1 | Watchlist | Edit an entry, click "Remove from watchlist" | A confirmation step | Removed at once, no confirmation or undo | `before/dark-1440-watchlist-after-remove.png` | open |
| QA-11 | P1 | Settings: Integrations, System health | Open either section with `DECIDE_BACKEND=rules` | Rules backend shown as running locally | "Rules backend · Off" and "Decision model · Off", though it answers every investigation | `before/dark-1440-settings-integrations.png`, `before/dark-1440-settings.png` | open |
| QA-12 | P1 | Top bar | Click "Search cases, phones, URLs", type a case title (T2) | Matches, or copy that says what it searches | "No results found": the palette only lists pages and commands | `before/flows/palette.png` | open |
| QA-13 | P2 | Several | Read case header, identifiers, pipeline messages, evidence | Correct plurals | "1 evidence item(s)", "also in 1 other case(s)", "1 page(s)", "4 finding(s)", claim statements "in 1 other case(s)" | `before/dark-1440-t2-overview.png` | open |
| QA-14 | P2 | Case overview | Upload a WhatsApp export with 7 messages plus 2 files, run | Counts agree or say what they count | Pipeline "Verified 10 evidence item(s)" while the header says 3 | `before/dark-1440-q1-overview.png` | open |
| QA-15 | P2 | Missing case, entity, expired session | Open `/cases/<unknown id>` | One request per resource | Each 404 or 401 is retried once (twice the failed requests and console errors, slower error state) | sweep log | open |
| QA-16 | P2 | New case upload | Add an empty `.txt` | "The file is empty" | "Unsupported file type" | `before/dark-1440-new-case-uploads.png` | open |
| QA-17 | P2 | Watchlist dialog | Type URL, value "not a url at all", submit | "Not a valid URL" | "Not a valid url: check the value" | `before/dark-1440-watchlist-invalid.png` | open |
| QA-18 | P2 | Sidebar | Sign in as Demo Investigator at 1440 px | Name readable | "Dem…" next to the role chip | `before/dark-1440-dashboard.png` | open |
| QA-19 | P2 | Browser tab | Open any page | Tab title names the page | Always "VAJRANEX AI"; route titles exist only for the breadcrumb | n/a | open |
| QA-20 | P2 | Settings: System health, Integrations | Open System health | Sentence-case, user-facing details | "offline mode (LLM_ENABLED=false)", "rules backend (no model configured)" | `before/dark-1440-settings.png` | open |
| QA-21 | P2 | Graph (empty workspace) | Sign up, open Graph | Empty state with a primary action | No action; an idle inspector ("Select a node...") sits beside the empty graph | `before/dark-1440-empty-graph.png` | open |
| QA-22 | P2 | Case evidence (viewer) | Sign in as a viewer, open Evidence | The list uses the full width | List in the left two thirds, empty right column (the add panel is hidden for viewers) | `before/viewer/dark-1440-t2-evidence.png` | open |
| QA-23 | P2 | Sidebar status | Stop the backend while a page is open | Indicator turns offline when requests fail | "API online" for up to 30 s while the page shows errors | `before/dark-1440-backend-down-inapp-dashboard.png` | open |
| QA-24 | P2 | Claims tab | Confirm or reject a claim | The list shows the verdict | Only the detail pane says "Rejected by ..."; the row looks unchanged | `before/dark-1440-q1-claim-reject.png` | open |
| QA-25 | P2 | Case graph tab | Graph tab, Claims tab, back to Graph | Layout, zoom and selection kept | The graph remounts: re-seeded layout and a new fit (known item) | `before/flows/graph-after-tab-switch-400ms.png` | open |
| QA-26 | P2 | Case overview | Open T2 Overview | Cards sized to content | "Top claims" stretches to the right column's height with a large empty area | `before/dark-1440-t2-overview.png` | open |
| QA-27 | P2 | Identifiers | Investigate the bank alert (G2) | Balance not an identifier | "Avl Bal Rs 23,410.55" listed as a Transaction (the decision cues already ignore balances) | trial log | open |
| QA-28 | P2 | Claims | Read T2's claims | Identifiers written the same way | URL claim defanged ("hxxp://technova-careers[.]in/") but "Domain technova-careers.in also appears..." raw | `before/dark-1440-t2-claims.png` | open |
| QA-29 | P2 | Case lifecycle | SBI KYC SMS with threat intelligence unreachable | S3 Phishing delivery reached (lookalike link confirmed) | S4 and S5 reached, S3 "not observed" | `before/dark-1440-slow-run-done.png` | open |

Counts: P0 5, P1 7, P2 17.

## Checked and working

- Sign in, sign up (field errors, password policy), sign out, guarded routes (`/sign-in?next=`), silent refresh after the access token expires, rate limiting (5 attempts, then "Try again in 55 seconds").
- Dashboard ranges (7, 30, 90 days) under 170 ms each; empty dashboard with a primary action.
- New case: title validation, per-file hashing, rejection of `.exe`, 21 MB and duplicate files, WhatsApp export parsed into 7 timed messages, PDF metadata check, screenshot stored.
- Live pipeline over SSE, re-run, slow LLM (extraction cancelled at 12 s, run finished in 12.2 s, narrative fell back to the template), threat intelligence unreachable (each source listed under limitations), offline mode (no lookups, stated in limitations).
- Claims: open, Confirm and Reject persist with the investigator's name; notifications bell opens the matched case and marks it read; watchlist add, edit, duplicate and invalid values; viewer is read-only everywhere (no run, upload, feedback or watchlist edits).
- Another workspace's case, claim, entity, campaign and watchlist ids all answer 404, for reads and writes.
- Backend down at load: "Cannot reach the VAJRANEX API" with Retry; in-app: per-page error with Retry.
- No layout overflow at 1280, 1440 and 1920 px; dark and light both checked.
- Zero console errors on every page in the sweep, apart from the browser's own "Failed to load resource" lines for intended 4xx answers (missing ids, wrong password, validation).
- Em dashes appear only as the empty-cell placeholder in tables and KPIs, not in copy.
