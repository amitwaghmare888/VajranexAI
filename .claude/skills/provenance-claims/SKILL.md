---
name: provenance-claims
description: Use when working on the SQLite provenance store (tool_runs, artifacts, claims), evidence hashing, the corroboration engine, claim status (CONFIRMED, INFERRED, CONTEXT) or confidence calculation. Do not use for Neo4j graph writes.
---

# Provenance Store and Corroboration Engine

Goal: every conclusion is traceable as Tool/source -> Artifact -> Evidence -> Claim -> Confidence.

## Tables (SQLModel, backend/app/provenance/models.py)
```
cases(id, title, created_at, status)
evidence(id, case_id, kind, source_name, sha256, storage_path, created_at)
tool_runs(id, case_id, evidence_id, tool, tool_version, params_json, started_at, finished_at, status, error)
artifacts(id, tool_run_id, kind, payload_json, span_text, created_at)
claims(id, case_id, statement, status, severity, confidence, stage_id, mitre_ids_json, created_at)
claim_support(claim_id, artifact_id, family, weight)
anomalies(id, case_id, description, artifact_id)
```
`sha256` is computed on the raw uploaded bytes in `core/hashing.py` at ingestion, before any processing.

## Corroboration engine (backend/app/corroboration/engine.py)
Input: all Signals from all findings + KG queries. Output: Claims.

1. Group signals into candidate claims using claim templates, e.g.
   - "Message impersonates organization X" (text pattern + url_to_org_mismatch)
   - "Link in evidence is known malicious" (url_intel verdicts)
   - "Same identifier reused across cases" (shared_entities)
   - "Voice sample shows synthetic characteristics" (audio_spectral)
   - "Possible SIM swap on victim number" (telecom events)
2. Independence: a supporting signal counts as independent only if its `family` differs (e.g. virustotal and urlhaus are different families; two regex hits are the same family).
3. Confidence = noisy-OR over independent families: `1 - prod(1 - c_i)`, then capped at 0.97. Within one family take the max.
4. Status:
   - CONFIRMED: two or more independent families, confidence >= 0.8
   - INFERRED: one family, or LLM-reasoned link backed by at least one artifact
   - CONTEXT: informational fact (e.g. domain registered 3 days ago) that explains but does not accuse
5. Severity from the highest supporting signal severity, raised one level if CONFIRMED.
6. Each claim gets `claim_support` rows. A claim with zero support rows is a bug; assert it.

## Instructions
1. Keep templates as data (a list of dicts) so new claim types need no engine changes.
2. The LLM may only rewrite claim statements into readable English. It must not change status or confidence.
3. Test: fixture findings -> expected claims with exact status and confidence to 2 decimals.
