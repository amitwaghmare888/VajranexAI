# VAJRANEX AI: Build Plan (about 5 to 6 weeks)

Principle: one thin end-to-end slice first, then widen. After Day 7 the product always runs end to end.

## Sprint 0 (Days 1 to 3): Foundation
Setup per START_HERE. Monorepo scaffold, engineering tooling (uv, pnpm, pre-commit, CI, import-linter), auth + workspaces + audit log, provenance store with migrations, core schemas, OmniRoute client, Laya + rules decision backends, app shell and Stitch design tokens. Data download starts.

## Sprint 1 (Days 4 to 7): Vertical slice
Paste text -> text_agent (rules + text_clf + Laya decisions + LLM extraction) -> KG write -> 2 claim templates -> stage classifier -> basic report. Investigation runs as background job with SSE timeline.
Exit: fake-job WhatsApp message produces entities, graph, claims, stage, report.

## Sprint 2 (Week 2): All evidence types
WhatsApp export parser, screenshot OCR, PDF agent, URL agent (url_clf + VirusTotal + Safe Browsing + URLhaus + AbuseIPDB, cached, circuit breakers), voice agent (KAVACH features + audio_clf + optional whisper transcript), telecom simulation. Upload hardening. Laya calibration on dev split. Offline mode.
Exit: golden case with 5 evidence types, with and without keys, under 90 s.

## Sprint 3 (Week 3): Intelligence layer
Full KG queries, all claim templates, noisy-OR corroboration, MITRE mapping, transition-matrix prediction with graph boosts, similar cases, watchlist, entity profile pages, campaign detection. Laya fine-tuning on Colab if time allows.
Exit: golden-case tests pass exactly.

## Sprint 4 (Week 4): Product and trust
Scrollytelling landing page, report PDF, sealed evidence bundle, complaint-ready pack, investigator copilot (grounded tools), claim feedback, Quick Check (English/Hindi), notifications, Settings/Health, dashboard, OWASP ZAP scan fixes, all UI states.
Exit: `/demo-check` passes twice in a row; `make demo` works offline.

## Sprint 5 (Week 5): Evaluation
Synthetic case generator, eval runs, ablation (isolated vs KG vs full), prediction baselines, decision-layer comparison (rules vs Laya raw/calibrated/fine-tuned vs LLM), campaign detection precision/recall, latency. Results page in the app and real numbers on the landing page.

## Sprint 6 (Week 6): Report and viva
Report chapters and diagrams per project-documentation, ATTRIBUTION, user manual, backup demo video, viva question rehearsal.

## Cut list (drop in this order)
1 Investigator copilot 2 Complaint pack Hindi version 3 Laya fine-tuning (keep calibration) 4 PDF export (keep HTML) 5 Whisper transcripts 6 Neo4j (NetworkX fallback)
Never cut: provenance, corroboration, stage + prediction, offline mode, security basics, evaluation with ablation.
