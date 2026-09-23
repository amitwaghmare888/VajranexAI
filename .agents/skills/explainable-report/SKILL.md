---
name: explainable-report
description: Use when building the VAJRANEX case report (JSON, UI view or PDF export) that explains risk, claims, corroboration, current stage, predicted next stage and recommended actions. Do not use for claim computation itself.
---

# Explainable Investigation Report

A report never shows a bare score. It shows why.

## Report schema (report/builder.py -> CaseReport)
```
case_id, generated_at
risk_level: LOW | MEDIUM | HIGH | CRITICAL      # from claim severities, not from an LLM
risk_rationale: list[str]                       # one line per top claim
current_stage: {id, name, confidence, evidence_ids}
predicted_next: [{id, name, probability, because[]}]  # top-2
claims: [{id, statement, status, severity, confidence, mitre_ids, support:[{artifact_id, tool, family, excerpt}]}]
entities_summary: {Phone: n, URL: n, ...}, cross_case_links: [...]
timeline: [{ts, evidence_id, kind, stage_hint}]
recommended_actions: list[str]                  # from a rule table keyed by stage and claim type
limitations: list[str]                          # e.g. "Telecom events are simulated", "Audio analysis is heuristic"
narrative: str                                   # LLM-written summary, generated only from the fields above
```

## Rules
1. Build all structured fields deterministically first. Then pass ONLY the structured report to the LLM to write `narrative` (max 180 words, formal, no new facts).
2. After generation, check the narrative: every phone, URL or amount it mentions must exist in the report; otherwise regenerate once, then fall back to a template narrative.
3. Recommended actions come from `report/actions.yaml` (e.g. S3 -> "Report and block the URL; preserve the message"; S6 -> "Contact the telecom provider to verify SIM status; freeze linked bank access").
4. `limitations` is mandatory and must list any simulated or heuristic inputs used in this case.
5. Export: JSON via API, HTML view in the UI, PDF via WeasyPrint from the same HTML template.
