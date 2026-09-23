---
description: Dry-run the viva demo on the golden cases
---
1. `docker compose up -d neo4j`, then start backend with `USE_FIXTURES=true` and the frontend.
2. For each golden case in `data/cases/golden/`: create case, upload evidence, run investigation.
3. In the Antigravity browser, check: live timeline completes, graph renders, claims show corroboration chains, stage bar and prediction appear, PDF export works.
4. Record timings and any failures in `docs/DEMO_LOG.md`.
