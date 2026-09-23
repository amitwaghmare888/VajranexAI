---
name: vajranex-architecture
description: Use when creating folders, adding a new module, wiring the orchestrator, or deciding where code belongs in VAJRANEX AI. Do not use for pure styling work.
---

# VAJRANEX Architecture Map

## Use this skill when
- Scaffolding the repo or a new module
- Wiring agents into the LangGraph orchestrator
- Unsure which folder or schema a piece of code belongs to

## Repository layout
The detailed backend layering (api -> services -> domain/repositories/infra) and frontend feature-sliced layout are defined in the `engineering-standards` skill; this map shows the domain modules.
```
vajranex/
  .agents/                 # rules, skills, workflows (this kit)
  legacy_kavach/           # read-only reference copy of KAVACH
  backend/
    app/
      api/                 # FastAPI routers: cases, evidence, investigate, graph, claims, report, stream (SSE)
      core/                # config.py, llm.py, schemas.py, hashing.py, normalize.py
      tools/               # deterministic analyzers: url_intel, audio_spectral, doc_parser, scam_patterns, telecom_sim, company_check, ocr, whatsapp_parser, pii_mask
      decide/              # decision layer: Laya default, llm, rules, typesafe backends; calibration.json
      ml/                  # local models: url_clf, text_clf, audio_clf, embeddings (trained artifacts in ml/artifacts/)
      cache/               # SQLite response cache for LLM and threat intel
      agents/              # text_agent, document_agent, url_agent, voice_agent, telecom_agent
      orchestrator/        # graph.py (LangGraph StateGraph), state.py
      kg/                  # neo4j_client.py, writer.py, queries.py, schema.cypher
      provenance/          # models.py (SQLModel), repo.py
      corroboration/       # engine.py (claims, confidence)
      stages/              # taxonomy.py, classifier.py, transitions.py, mitre_map.py
      report/              # builder.py
    tests/
  frontend/                # React app
  data/
    public/                # downloaded public datasets (gitignored if large)
    cases/                 # synthetic multi-stage case bundles (JSON + files)
  eval/                    # evaluation scripts, results, ablation
  docs/                    # ARCHITECTURE.md, DESIGN.md (from Stitch), API.md, REPORT_NOTES.md
  docker-compose.yml       # neo4j + backend + frontend
```

## Core contracts (backend/app/core/schemas.py)
```python
EvidenceKind = Literal["text", "chat", "pdf", "url", "audio", "telecom_event", "transaction"]
EntityType = Literal["Person","Phone","Email","URL","Domain","IP","Account","Organization",
                     "Message","Document","Transaction","Device"]
StageId = Literal["S1_INITIAL_CONTACT","S2_SOCIAL_ENGINEERING","S3_PHISHING_DELIVERY","S4_CREDENTIAL_HARVEST",
                  "S5_IMPERSONATION","S6_ACCOUNT_TAKEOVER","S7_FINANCIAL_EXPLOITATION","S8_MONEY_MOVEMENT"]

class EvidenceItem(BaseModel):
    id: str; case_id: str; kind: EvidenceKind; sha256: str
    source_name: str; storage_path: str | None = None; text: str | None = None

class Entity(BaseModel): type: EntityType; value: str; raw: str
class Relation(BaseModel): src: Entity; rel: str; dst: Entity

class Signal(BaseModel):
    name: str; family: str            # family = tool family, used for independence in corroboration
    severity: Literal["LOW","MEDIUM","HIGH","CRITICAL"]
    confidence: float; detail: str; artifact_id: str

class StageHint(BaseModel): stage: StageId; confidence: float; reason: str; artifact_ids: list[str]

class AgentFinding(BaseModel):
    agent: str; evidence_id: str; tool_run_ids: list[str]
    entities: list[Entity]; relations: list[Relation]
    signals: list[Signal]; stage_hints: list[StageHint]; summary: str
```

## Orchestrator (LangGraph)
State: `case_id, evidence[], findings[], claims[], stage_assessment, prediction, report`.
Nodes: `route_evidence` -> specialist agents in parallel (fan-out by evidence kind) -> `kg_write` -> `corroborate` -> `classify_stage` -> `predict_next` -> `build_report`.
Each node emits an SSE event `{node, status, message, ts}` so the UI can show the live investigation.

## Instructions
1. Deterministic logic goes in `tools/`, LLM usage goes in `agents/`. An agent calls tools, then optionally the LLM.
2. New shared types go in `core/schemas.py` only.
3. Every API response is a Pydantic model.
4. Update `docs/ARCHITECTURE.md` when you add a module.
