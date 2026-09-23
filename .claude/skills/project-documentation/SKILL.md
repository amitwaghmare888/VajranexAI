---
name: project-documentation
description: Use when writing the VAJRANEX project report (black book), diagrams (UML, DFD, architecture), API docs, README, or viva preparation material for the Mumbai University major project.
---

# Project Documentation and Report

## Living docs (keep updated every sprint)
- docs/ARCHITECTURE.md with Mermaid diagrams: system architecture, pipeline sequence, KG schema, deployment.
- docs/API.md generated from OpenAPI (link to /docs on the running app).
- docs/adr/ decisions; docs/SECURITY.md; docs/REPORT_NOTES.md (data sources, synthetic data method, prior matrix sources, evaluation results).
- docs/ATTRIBUTION.md: KAVACH credit and permission note, datasets and licenses, models (Laya, sentence-transformers), libraries.

## Diagrams expected in the report (Mermaid or draw.io, exported as PNG)
Use case diagram, DFD level 0/1/2, class diagram (core domain models), sequence diagram (investigation run), activity diagram (evidence ingestion), component and deployment diagrams, ER diagram of provenance DB, KG schema diagram.

## Report chapter outline (confirm against the department's format)
1 Introduction (problem, motivation, objectives, scope) 2 Literature survey (5 key papers, comparison table, gap) 3 Requirements (functional, non-functional, hardware/software) 4 System design (architecture, modules, diagrams, KG schema, stage taxonomy) 5 Implementation (stack, modules, algorithms: corroboration, stage classification, prediction, decision layer calibration; KAVACH attribution) 6 Testing (unit, integration, golden cases, security scan) 7 Results and evaluation (metrics, ablation, decision model comparison, screenshots) 8 Conclusion, limitations, future scope. References in IEEE style. Appendix: user manual.

## Writing rules
Formal, no em dashes, no novelty overclaims ("first", "no one has"), every number from eval/results, every figure captioned and referenced in text.
