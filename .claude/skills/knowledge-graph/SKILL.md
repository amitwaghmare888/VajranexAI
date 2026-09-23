---
name: knowledge-graph
description: Use when writing to or querying the VAJRANEX Neo4j Knowledge Graph, designing node/relationship types, entity resolution, cross-case linking, or graph features for stage and prediction. Do not use for provenance tables (use provenance-claims).
---

# Knowledge Graph (Neo4j)

The KG is the core research component: it turns separate findings into one connected case picture.

## Use this skill when
- Editing `backend/app/kg/`
- Adding a node label or relationship
- Computing graph features used by corroboration, stage or prediction

## Schema
Node labels (every node has `key` = "<type>:<normalized value>", unique constraint on key):
Case, Evidence, Person, Phone, Email, URL, Domain, IP, Account, Organization, Message, Document, Transaction, Device, Claim, Stage

Relationships:
```
(Evidence)-[:PART_OF]->(Case)
(Evidence)-[:MENTIONS {agent, artifact_id}]->(any entity)
(Message)-[:CONTAINS]->(URL)
(URL)-[:HOSTED_ON]->(Domain)-[:RESOLVES_TO]->(IP)
(Person)-[:USES]->(Phone|Email|Account|Device)
(Phone)-[:CONTACTED {ts}]->(Phone)
(Message|Document)-[:CLAIMS_TO_BE]->(Organization)
(Account)-[:TRANSFERRED_TO {amount, ts}]->(Account)
(Phone)-[:SIM_EVENT {type, ts, simulated:true}]->(Device)
(Claim)-[:SUPPORTED_BY]->(Evidence)
(Case)-[:AT_STAGE {confidence}]->(Stage)
```
Put constraints and indexes in `kg/schema.cypher` and run them on startup.

## Writing rules
1. Always `MERGE` on `key`, then `SET` properties. Writes must be idempotent: re-running an investigation must not duplicate nodes.
2. Entities are shared across cases. That is intentional: the same phone or domain appearing in two cases is a key signal.
3. Every relationship created from a finding carries `artifact_id` so the UI can jump from edge to evidence.
4. Batch writes with `UNWIND $rows AS r` per finding. No per-entity round trips.

## Graph queries used by the pipeline (kg/queries.py)
- `case_subgraph(case_id, depth=2)`: nodes and edges for the UI (Cytoscape JSON: `{data:{id,label,type}}`).
- `shared_entities(case_id)`: entities in this case that also appear in other cases (cross-case reuse signal).
- `url_to_org_mismatch(case_id)`: Message claims Organization X but links to a Domain not owned by X (impersonation signal).
- `evidence_bridges(case_id)`: entities connecting two or more evidence items of different kinds (used by corroboration independence).
- `graph_features(case_id)`: dict of numeric features for stage and prediction (counts per entity type, number of cross-kind bridges, shared-entity count, presence of SIM_EVENT, presence of TRANSFERRED_TO, max degree).

## Fallback
If Neo4j is not available, `kg/networkx_backend.py` implements the same query functions over NetworkX so tests and demos still run. Keep both behind the `GraphStore` interface.

## Do not
- Store raw evidence text in the graph. Store IDs and short labels; text stays in provenance.
