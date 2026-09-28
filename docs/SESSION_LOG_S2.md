# Session log: Sprint 2 (all evidence types and threat intelligence)

Branch: `feat/sprint2-evidence-intel`. Nothing was merged, force-pushed or rewritten, and `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched.

Limits for the 7.7 GB laptop:
- Laya, Neo4j and Whisper were never run (`DECIDE_BACKEND=rules`, SQLite graph store).
- After each step only ruff, mypy and the tests for the changed code ran. The full gates ran at B6, B9 and F1.
- No dev server or browser ran before F2.

## Per-step results

| Step | Result | Commit |
|---|---|---|
| Part A: carried over from Sprint 1 fixes | Step durations measured in ms at the source; every reached lifecycle stage filled, gaps shown as not observed; case references VX-YYYY-NNNN; dashboard with real workspace data; pattern rules and the rules decision backend made one `lexical` family (golden moved from CONFIRMED 0.97 to INFERRED 0.93); LLM narrative written as a follow-up job. | `8d622ef`, `f040808`, `2764285`, `d13081a`, `dc25472`, `2e27be4`, `0a8903a`, `3822cfd`, `7bb1433` |
| Part A: evidence ingestion | Upload API (magic-byte types, 20 MB per file, 100 MB per case, SHA-256 before anything else); WhatsApp export splitting into timed messages; document agent for PDFs; local OCR of screenshots; case timeline; URL lists as evidence; New case upload UI, Evidence and Timeline tabs; golden WhatsApp job scam with three files; storage errors, long-path warning and the Sprint 2 E2E. | `41151ba`, `7c11157`, `f055c09`, `c3880d5`, `d61a490`, `f83c52b`, `62cbc33`, `df75225`, `241f5ca` |
| B1. Threat-intelligence clients | One adapter per source (VirusTotal, Safe Browsing, URLhaus, AbuseIPDB, IPQS URL and phone). Fixed answer order: disabled, fixture, not configured, cached (24 h), circuit open, over budget (90%), rate limited, live (8 s timeout). Nothing raises; keys only in headers or form bodies; usage per source and period in `ti_usage`. | `3f8537b` |
| B2. URL agent | Local heuristics ported from KAVACH plus a brand look-alike check (one `url_heuristic` family); one tool run, `ti_verdict` artifact and signal family per source; links found in text and documents checked once per run. Resumed from an uncommitted state: the failing offline test (the "threat intelligence was off" note added once per source, six times) was fixed at the source with `AgentContext.note`, which adds a limitation only once, and every caller goes through it. Review fixes: IPs from VirusTotal's DNS answers now cite that verdict (they cited the URL facts, which do not contain them) and are validated as IP addresses; the unused `extract_urls` port was removed; the `type: ignore` on the signal family was replaced by the `SignalFamily` type. Tests: agent, heuristics, a pipeline test that a link in two texts is checked once. | `adc094a` |
| B4. Corroboration for links | Template "Link is a known malicious or phishing URL" (families `virustotal`, `safe_browsing`, `urlhaus`, `ipqs_url`, `url_heuristic`; S3; T1566) is made per link: signals carry a `subject` (the canonical URL), so signals about different links never corroborate each other. It needs at least one threat-intel verdict; heuristics alone only corroborate. "Lookalike domain impersonates a brand" (S5; T1583.001, T1656): the `brand_lookalike` heuristic plus the evidence naming the same brand (the text agent now records brand names found outside links and emails as organisations, family `lexical`; LLM organisations count as `llm`). Noisy-OR over family maxima capped at 0.97; `claim_support` rows for every artifact; corroboration engine version 2. Report actions for both claim types. Goldens now assert the exact claim set. | `ca4f0df` |
| B6. Telecom simulation | `tools/telecom_sim.py` ports KAVACH's SIM swap demo sequence (SIM change, device switch, location jump, OTP flood; rule weights 35/25/30/40; cumulative risk 40, 65, 95, 99) with the attribution header. `POST /cases/{id}/evidence/telecom-simulation` (admin and investigator; viewers 403; number validated to E.164) adds four `telecom_event` items: the text is the event record's JSON (hashed and re-verified at ingest), metadata and the API say `simulated: true`, each item is audited as a simulated creation. The telecom agent reads the verified record (never the metadata) and returns a `telecom` signal, an S6 hint and Phone -SIM_EVENT-> Device; the report notes that the events are simulated. New claim template "Possible SIM swap on the victim's number" (S6, T1451). UI: a Telecom simulation card on the Evidence tab for editors and a Simulated badge in the evidence list and timeline. Vitest now runs 4 workers (a worker per core starved the 8 GB laptop and route tests timed out). Full gates: backend 446 passed, 2 skipped (real Laya, Tesseract); frontend lint, types, format and 109 tests green. | `0ce96ae`, `2afe979` |
| B7. Settings: Integrations, Offline mode, Usage | `GET /api/v1/workspace/integrations` (any member): per source label, key configured or not (never the key), mode (live, fixtures, disabled; disabled while the workspace is offline), circuit, used against budget and period, over budget, cache hits, failures; AI gateway readiness and endpoint (host and port); decision model readiness and backend. `PUT /api/v1/workspace/offline-mode` (admins; audited once per change). Offline mode is a workspace column (migration `7c1e4b2a9d10`); ingest sets `allow_external=False` for the run, and then the URL agent makes no lookup (answers already in the 24 h cache are still used), `LlmClient.structured` and an LLM decision backend are not called (rules answer; Laya stays local), no LLM narrative is queued, and the report says offline mode was on. UI per the Stitch settings screen: AI gateway card with Test connection, Decision model card, sources with status and usage, the Offline mode switch (read-only for non-admins) and a Usage table; loading and error states. Threat-intel source labels moved to `infra/threat_intel` (one list for the agent and Settings). | `8954160` |
| B8. Claims tab | `GET /api/v1/cases/{id}/claims`: the latest run's claims (highest confidence first) with the corroboration chain per supporting artifact: family, weight, tool and source (the threat-intel source for verdicts), a verdict label, tool run time, artifact ID, evidence name and SHA-256, and an excerpt of the evidence text with the matched span's offsets (case-insensitive match; the span alone when the evidence has no text, e.g. PDF metadata). `POST /api/v1/claims/{id}/feedback` (admin and investigator): Confirm or Reject stored in `claim_feedback` (migration `b3d5e7f90a12`) with user and time, every one kept for evaluation, audited, never changing the claim. The report's URL identifiers carry the threat-intel sources that flagged them, and entity chips show a "Malicious · N" or "Suspicious · N" badge. UI per the Stitch claims screen: claims grouped by status with counts, severity filter, MITRE chip, confidence bars with their source; the detail panel shows the chain, the excerpt with the span in a `mark` (all text, never HTML), the SHA-256 and Confirm and Reject (hidden from viewers) with the newest feedback. Loading, empty and error states; 7 route tests. | `46917a2` |
| B9. Golden phishing_link_case | `backend/tests/golden/phishing_link_case/`: a synthetic SBI KYC message with the look-alike `sbi-kyc-update.in/login`, Google's public Safe Browsing test page, an OTP request and a fake helpline (`+91 90000 12345`). Pinned for two variants: with threat-intelligence fixtures and with threat intelligence off (no key needed for either). Full gates: backend 463 passed, 2 skipped; frontend lint, types, format and 121 tests green. Pushed. | `fd87290` |
| F1. /verify | The first run failed: `/verify` sets `USE_FIXTURES=true`, pydantic-settings reads the process environment even with `_env_file=None`, and ten live-path threat-intelligence tests (nine from B1, one from B7) took the fixture path. Fixed at the source: the shared test settings and the threat-intel test helper pin `use_fixtures=False`. Rerun green: ruff, format, mypy, import contracts; backend 463 passed, 2 skipped (with `USE_FIXTURES=true`); frontend lint, types and 121 tests. | `88c5931` |
| F2. E2E and screenshots | `frontend/e2e/evidence-flow.e2e.ts` extended: three files on New case, the run, Overview, Timeline, Claims (chain with a highlighted span and SHA-256), Report, a simulated SIM swap (four Simulated items), Settings > Integrations (six sources, no key shown) and the Dashboard with data; zero console errors. Passed against a scratch database. 14 screenshots (see below). | this commit |
| F3. Live run | One case over HTTP against a fresh scratch database with live threat intelligence and the LLM on. Run succeeded in 8.4 s; 8 live lookups (cap 10). See "F3 live run" below. | no code change |
| F4. Architecture doc | `docs/ARCHITECTURE.md` updated for Sprint 2: status, layers (`ti_usage`, `claim_feedback`, offline column, storage, isolated parsers, threat intel), the four agents, a Sprint 2 section (evidence intake, agents, threat intelligence answer order, templates with engine version 2, offline mode, claims and settings APIs, golden cases) and the new frontend tabs and Settings sections. | this commit |
| F5. Session log | This file: F2 to F5, the F3 results, screenshots, future work and next steps. | this commit |

## Decisions

- **Per-link claims (B4).** Without a subject, a shortener heuristic on one link and a VirusTotal verdict on another would have confirmed each other. `Signal.subject` is optional, so existing agents are unchanged.
- **"Known" needs a verdict (B4).** A claim that a link is *known* malicious made only from local heuristics would overstate them, so the template needs one `ti_url:` signal. Offline, a look-alike link still produces the impersonation claim when the message names the brand.
- **Simulated SIM events alone do not mark S6 reached (B6).** The four events are one family, so the SIM swap claim is INFERRED 0.80; the stage classifier lets a claim replace the hints it was built from, so S6 scores 0.6 × 0.80 = 0.48, under the 0.5 threshold. S6 is still boosted ×1.5 as a next stage by the `has_sim_event` graph feature. Thresholds are tuned in Sprint 5 calibration, not per feature.
- **Keys are not shown masked either (B7).** The Stitch screen shows masked keys; the sprint brief says "never the key", so a source shows only "Key configured" or "No key", and there is no Add key button (keys live in `.env`).
- **Offline mode covers the LLM too (B7).** OmniRoute runs locally but forwards prompts to cloud providers, so offline mode also skips LLM extraction, an LLM decision backend and the narrative. Cached threat-intelligence answers are still used, as the Stitch copy promises ("only local models and cached results").
- **A domain never corroborates itself (B4).** Brand names are looked for with links, domains and emails masked out, so `sbi-kyc-update.in` is not read as the message naming SBI.

## Golden results

**phishing_link_case, with threat-intelligence fixtures:**
- Identifiers: URL `http://sbi-kyc-update.in/login` (flagged by VirusTotal, Safe Browsing, URLhaus, IPQS URL), Domain `sbi-kyc-update.in`, IP `203.0.113.45` (VirusTotal DNS answer, TEST-NET), URL `http://testsafebrowsing.appspot.com/s/phishing.html` (VirusTotal, Safe Browsing, IPQS URL), Phone `+919000012345`.
- Claims: link `sbi-kyc-update[.]in` CONFIRMED 0.97 (ipqs_url, safe_browsing, url_heuristic, urlhaus, virustotal); link `testsafebrowsing.appspot[.]com` CONFIRMED 0.97 (ipqs_url, safe_browsing, virustotal); look-alike domain imitates SBI CONFIRMED 0.88 (url_heuristic, lexical); coordinated scam indicators INFERRED 0.97 (lexical only); credential or OTP request INFERRED 0.93 (lexical only); names SBI CONTEXT 0.50.
- Stages: S3, S4 and S5 reached; current S5 Impersonation. Next: S7 Financial exploitation 0.78, then S6 Account takeover 0.22. Risk CRITICAL.

**phishing_link_case, threat intelligence off:** no link can be called known malicious; the impersonation claim stays CONFIRMED 0.88 on local evidence; S4 and S5 reached (S3 is not: the look-alike hint alone scores 0.45); next S7 0.58, then S3 0.25; risk CRITICAL.

**Before and after the independence fix (`0a8903a`, Part A):** the golden fake-job case moved from coordinated scam indicators CONFIRMED 0.97 and CRITICAL risk (pattern rules and the rules decision backend counted as two sources) to INFERRED 0.93 and HIGH risk (one lexical family). The WhatsApp job scam golden case (three files) keeps the payment request CONFIRMED 0.97 because the chat (lexical) and the screenshot (ocr) are independent.

## F3 live run

Setup: fresh scratch database `backend/var/live-s2/vx.db` (uploads in `var/live-s2/up`; an earlier scratch folder was moved to `var/live-s2-old`), migrated and seeded with generated demo passwords kept in the session scratchpad, never printed. Backend on 127.0.0.1:8000 with process environment only: `USE_FIXTURES=false THREAT_INTEL_ENABLED=true LLM_ENABLED=true DECIDE_BACKEND=rules GRAPH_BACKEND=sqlite IPQS_API_KEY=` (empty). `.env` was not edited. Docker Desktop was running and OmniRoute answered (`/health/ready`: database ok, LLM gateway ok, decision model disabled (rules), OCR unavailable (Tesseract not installed)). Keys configured: VirusTotal, Safe Browsing, AbuseIPDB; URLhaus has no key; IPQS forced off.

Case: one case, signed in as the investigator over HTTP, with two evidence items: the TechNova message (`fake_job_hinglish/message.txt`, pasted text) and a URL list with `http://testsafebrowsing.appspot.com/s/phishing.html`.

Per-node durations (from the run's events):

| Node | ms |
|---|---|
| ingest (2 items verified against SHA-256) | 15 |
| agents (3 findings, 17 signals, 14 entities; LLM extraction 5.6 s, lookups ~2 s) | 8093 |
| kg_write (20 nodes, 24 edges, 0 shared) | 47 |
| corroborate (4 claims: 2 confirmed, 2 context) | 47 |
| classify_stage | 31 |
| predict_next | 0 |
| build_report (template narrative, LLM narrative queued) | 15 |
| run total | 8438 |
| narrative (follow-up job, finished 4.2 s after the run) | 4156 |

Narrative: it arrived after the run as designed, but both LLM attempts (`vx-narrate`, `openai/gpt-oss-20b`, 2.2 s and 1.9 s) were rejected by the fact check (`unknown_identifier`, URL), so the report kept the template narrative. Cause: `extract_identifiers` reads a bare domain in the narrative (for example `technova-careers.in` or `appspot.com`) as the URL `http://<domain>/`, which is not among the report's identifiers (they list it as a Domain). See future work.

Threat intelligence, per source (8 live calls, all OK; no key appeared in logs or responses):

| Source | Indicator | Status | Verdict | Latency |
|---|---|---|---|---|
| Google Safe Browsing | `testsafebrowsing.appspot.com/s/phishing.html` | ok | malicious (SOCIAL_ENGINEERING) | 218 ms |
| VirusTotal URL | same | ok | malicious (12 of 92 engines, 2 suspicious) | 687 ms |
| VirusTotal domain | `appspot.com` | ok | clean (0 of 91) | 606 ms |
| AbuseIPDB | `74.125.202.113` (VirusTotal DNS answer) | ok | clean (0 reports, Google LLC) | 343 ms |
| AbuseIPDB | `74.125.202.139` | ok | clean (1 report, confidence 0) | 254 ms |
| Google Safe Browsing | `technova-careers.in/apply` | ok | clean (not listed) | 99 ms |
| VirusTotal URL | same | not found | unknown | 665 ms |
| VirusTotal domain | `technova-careers.in` | not found | unknown | 612 ms |
| URLhaus (URL and domain, both links) | | not configured | unknown | no call |
| IPQS URL (both links) | | not configured | unknown | no call |

Result: Safe Browsing test link CONFIRMED 0.97 (safe_browsing, virustotal); coordinated scam indicators CONFIRMED 0.97 (lexical, llm); "names TechNova Solutions Pvt Ltd" CONTEXT 0.50 twice (llm and lexical, see future work). `technova-careers.in` got no claim: no source flagged it, and local heuristics alone never call a link known. S1, S2 and S3 reached; current S3 Phishing delivery 0.95; next S4 Credential harvest 0.52, then S7 Financial exploitation 0.28; risk CRITICAL. Limitations listed URLhaus and IPQS URL as not configured. Afterwards the backend was stopped; ports 8000 and 5173 were free.

## Screenshots

`.playwright-mcp/sprint2/` (git-ignored), 1280 px, dark and light (14 files): `new-case`, `case-overview`, `timeline`, `claims`, `evidence`, `settings-integrations`, `dashboard`, each as `<name>-1280-dark.png` and `<name>-1280-light.png`.

## Skipped and future work

- B3 (IPQS phone agent): skipped by decision, the IPQS account has no credits. The `ipqs_phone` family stays defined but unused. The "Phone number has a fraud or VOIP risk profile" claim template was never written, so there was nothing to drop.
- B5 (voice agent): skipped by decision, ffmpeg is not installed. The `audio_spectral` family stays defined but unused.
- Tesseract is not installed on the laptop: screenshots keep their hash but their text is not read (the golden case and E2E use the text drawn on the image). ffmpeg is not installed either (blocks B5).
- Narrative fact check (found in F3): a bare domain in the LLM narrative is read as a URL and rejects the narrative. Compare such URLs against the report's Domain identifiers (or extract domains as Domain) and add a test with a narrative that names a domain.
- Duplicate organisation claim (found in F3): the LLM's "TechNova Solutions Pvt Ltd." (trailing period) and the lexical "TechNova Solutions Pvt Ltd" make two CONTEXT claims. Normalise organisation names (strip trailing punctuation) before the claim subject is built.
- Brand names written in Devanagari (for example एसबीआई) are not matched yet.

## Next steps

1. Open a pull request from `feat/sprint2-evidence-intel` to `main` and merge it with a merge commit (no squash, no rebase), after review.
2. Fix the two F3 findings above in Sprint 3, then repeat the live run once to confirm an LLM narrative passes the fact check.
3. Install Tesseract (and ffmpeg when B5 is picked up) on the demo laptop.
