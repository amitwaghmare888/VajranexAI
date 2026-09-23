---
name: campaign-intelligence
description: Use when building cross-case features in VAJRANEX: entity profile pages, fraud campaign detection (clusters of linked cases), watchlist alerts, and the grounded investigator copilot chat.
---

# Campaign Intelligence (cross-case features)

## Entity profile page
Click any phone, URL, domain, UPI/account or org to see: cases it appears in, first and last seen, roles (sender, link, beneficiary), linked entities, related claims, watchlist status, and a mini graph.

## Fraud campaigns
- Nightly or on-demand job: build a case-to-case graph where two cases are linked if they share at least one high-value entity (phone, UPI/account, domain, email) or have embedding similarity > 0.85.
- Clusters = connected components, then Louvain community detection (networkx or Neo4j GDS if available) for large components.
- Campaign page: member cases, shared entities, stage distribution, time span, dominant scam type (from decision layer stage/indicators).
- Evaluation: on synthetic data you planted shared identifiers, so measure campaign detection precision/recall against the planted ground truth.

## Watchlist and alerts
- Investigator marks entities as malicious or suspicious with a note. New evidence containing them creates an in-app notification and a CONTEXT or supporting signal (family `watchlist`).
- Notification center in the top bar; no email needed.

## Investigator copilot (grounded chat)
A chat panel on the case page that answers questions using ONLY predefined tools, never free-form database access:
tools: `get_case_summary`, `list_claims`, `get_entity_profile(value)`, `shared_entities(case_id)`, `similar_cases(case_id)`, `explain_stage()`, `get_evidence_excerpt(artifact_id)`.
- LLM via OmniRoute chooses tools (function calling) and writes the answer citing artifact ids; UI renders citations as clickable chips.
- No text-to-Cypher or text-to-SQL. Refuse questions outside the workspace's data.
- If the LLM is unavailable, the panel shows suggested quick questions that call the tools directly.
