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
| B6. Telecom simulation | `tools/telecom_sim.py` ports KAVACH's SIM swap demo sequence (SIM change, device switch, location jump, OTP flood; rule weights 35/25/30/40; cumulative risk 40, 65, 95, 99) with the attribution header. `POST /cases/{id}/evidence/telecom-simulation` (admin and investigator; viewers 403; number validated to E.164) adds four `telecom_event` items: the text is the event record's JSON (hashed and re-verified at ingest), metadata and the API say `simulated: true`, each item is audited as a simulated creation. The telecom agent reads the verified record (never the metadata) and returns a `telecom` signal, an S6 hint and Phone -SIM_EVENT-> Device; the report notes that the events are simulated. New claim template "Possible SIM swap on the victim's number" (S6, T1451). UI: a Telecom simulation card on the Evidence tab for editors and a Simulated badge in the evidence list and timeline. Vitest now runs 4 workers (a worker per core starved the 8 GB laptop and route tests timed out). Full gates: backend 446 passed, 2 skipped (real Laya, Tesseract); frontend lint, types, format and 109 tests green. | see git log |

## Decisions

- **Per-link claims (B4).** Without a subject, a shortener heuristic on one link and a VirusTotal verdict on another would have confirmed each other. `Signal.subject` is optional, so existing agents are unchanged.
- **"Known" needs a verdict (B4).** A claim that a link is *known* malicious made only from local heuristics would overstate them, so the template needs one `ti_url:` signal. Offline, a look-alike link still produces the impersonation claim when the message names the brand.
- **Simulated SIM events alone do not mark S6 reached (B6).** The four events are one family, so the SIM swap claim is INFERRED 0.80; the stage classifier lets a claim replace the hints it was built from, so S6 scores 0.6 × 0.80 = 0.48, under the 0.5 threshold. S6 is still boosted ×1.5 as a next stage by the `has_sim_event` graph feature. Thresholds are tuned in Sprint 5 calibration, not per feature.
- **A domain never corroborates itself (B4).** Brand names are looked for with links, domains and emails masked out, so `sbi-kyc-update.in` is not read as the message naming SBI.

## Skipped and future work

- B3 (IPQS phone agent): skipped by decision, the IPQS account has no credits. The `ipqs_phone` family stays defined but unused. The "Phone number has a fraud or VOIP risk profile" claim template was never written, so there was nothing to drop.
- B5 (voice agent): skipped by decision, ffmpeg is not installed. The `audio_spectral` family stays defined but unused.
- Brand names written in Devanagari (for example एसबीआई) are not matched yet.
