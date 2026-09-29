# Session log: Sprint 3A (bug fixes, reliability, graph and intelligence screens)

Branch: `feat/sprint3a-graph-intel`, from `main` at `9ede639` (contains the benign false-positive fix; `backend/app/tools/negation.py` present). The dev database was migrated with `alembic upgrade head` before starting and never reset. Nothing was merged, force-pushed or rewritten; `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched.

Limits for the 7.7 GB laptop: Laya, Neo4j and Whisper never ran (`DECIDE_BACKEND=rules`, SQLite graph store). After each step only ruff, mypy, eslint, tsc and the tests for the changed code ran; the full gates ran at 0d, 3, 6 and F1.

## Per-step results

| Step | Result | Commit |
|---|---|---|
| 0a. Narrative fact check | A bare domain in the LLM narrative (`technova-careers.in`) is read by `extract_identifiers` as the URL `http://<domain>/`. The fact check now accepts such a bare host (no `/` in what was written) when the report names it as a Domain or as the host of a reported URL. A domain the report does not name, and an unreported path on a reported domain, are still rejected. Test: `test_fact_check_accepts_a_bare_domain_the_report_names_as_a_domain_or_url_host`. | see git log |
| 0b. Duplicate organisation claims | `core/normalize.py` gains `organization_name` (trim, collapse whitespace, strip trailing punctuation) and `organization_key` (its casefold). The fix is at the source: the text agent's company mention and the LLM organisations now use `organization_key` as the graph value, so "TechNova Solutions Pvt Ltd." and "TechNova Solutions Pvt Ltd" are one `Organization` node, and `claims_from_organizations` groups by the same key. The claim shows the first cleaned name written with capitals. Tests: normalisation, and one claim with all three supports from three spellings. | see git log |
