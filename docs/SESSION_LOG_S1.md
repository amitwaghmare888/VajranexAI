# Session log: Sprint 1 vertical slice (stopped early)

Date: 2026-09-27. Branch: `feat/sprint1-vertical-slice`, created from an up-to-date `main` (`b069b21`, which includes the brand mark and P4). The session hit the usage limit during preparation, so **none of steps 1 to 12 is implemented yet**. No code was changed; this log is the only commit.

## Done
- Read the skills (architecture, specialised agent, KAVACH port, knowledge graph, provenance and claims, report, jobs, investigation UI), DESIGN.md sections 9.4 to 9.6, and the existing case, evidence, tool-run, artifact and claim repositories.
- Read the KAVACH reference `legacy_kavach/backend/src/services/ai.service.js`. It has 12 weighted fallback regex patterns (fee requests, no experience or no interview, unrealistic salary, WhatsApp-only contact, limited seats, free email domains, work from home, congratulations, interview waived, UPI payments, "selected for") and a company-name heuristic. These are the source for `tools/scam_patterns.py`, which needs the kavach-port attribution header.

## Findings that shape the implementation
1. **No evidence text column.** The `evidence` table stores only `storage_path`. Pasted text needs a small file store (e.g. `infra/evidence_store.py` under `backend/var/evidence/`, with random names) or a new column.
2. **Missing case fields.** `cases` needs `description`, `updated_at` and summary fields from the latest run (risk, current stage, predicted next, linked cases) for the Cases list.
3. **Claims need a `run_id`.** Claims are replaced per run and old runs are kept.
4. **`tool_runs` needs a metadata column.** LLM and decision metadata (model, latency, tokens, cache hit, fallback) should go in a `meta_json` column rather than `params_json`.
5. **CI sets `GRAPH_BACKEND=networkx`.** New graph settings must accept that value as an alias for the SQLite store, or CI must be updated to `sqlite`.
6. **`pyyaml` is locked** (runtime dependency of uvicorn's standard extras), so `stages/config.yaml` and `report/actions.yaml` can be YAML.
7. **Golden case design.** For "top-2 prediction contains S7", the message must stop before an explicit payment request: a job offer with urgency, a move to WhatsApp and an "official" UPI ID. The current stage is then S2, and the Account/UPI graph boost lifts S7 into the top 2.

## Next steps
Start at step 1 of the Sprint 1 prompt on this branch, using the findings above.
