---
name: investigation-ui
description: Use when building or changing the VAJRANEX React frontend, turning Google Stitch designs into components, or implementing the evidence graph, live agent timeline, claims panel or report view. Do not use for backend logic.
---

# Investigation Console UI

## Screens
1. Cases list: title, risk badge, current stage, updated time.
2. Case intake: drag-and-drop evidence (text paste, chat export .txt, PDF, URL list, audio, telecom simulation button), shows SHA-256 after upload.
3. Live investigation: vertical agent timeline fed by SSE (`/api/cases/{id}/stream`), each node showing status and a one-line message.
4. Evidence graph: Cytoscape.js (react-cytoscapejs), node color by entity type, edge click opens the supporting artifact, toggle "show cross-case links".
5. Claims and corroboration: list of claims with status chip (CONFIRMED / INFERRED / CONTEXT), severity, confidence, expandable corroboration chain (tool -> artifact -> excerpt), MITRE IDs.
6. Stage view: horizontal lifecycle S1..S8, reached stages filled, current stage highlighted, top-2 predicted next stages with probabilities and reasons.
7. Report: rendered CaseReport with "Export PDF".
8. Provenance browser: read-only tables tool_runs, artifacts, claims.
9. Dashboard: case counts by risk and stage, most reused identifiers across cases, recent activity.
10. Quick Check: paste one message or URL, get risk, stage, likely next step and plain-language advice in seconds (early-warning mode).
11. Watchlist: identifiers marked malicious by the investigator; new cases containing them are auto-flagged.
12. Settings/Health: offline mode toggle, which providers and threat-intel sources are reachable, cache hit rate, calls used today.
Also on the case page: "Similar cases" panel, timeline view (from WhatsApp timestamps), Confirm/Reject buttons on each claim (feedback stored for evaluation), IOC CSV export.

## Design source
- Designs come from Google Stitch. Before coding a screen, read `docs/DESIGN.md` (generated from the Stitch project via the Stitch MCP) and use its tokens.
- Convert Stitch HTML into typed React components; do not paste raw exported HTML into pages.
- The graph, timeline and stage bar are custom components; Stitch only provides their visual style.

## Rules
1. React 19 + Vite + TypeScript + Tailwind. Data via TanStack Query; types generated from the FastAPI OpenAPI schema (`openapi-typescript`).
2. Professional look: neutral dark or light theme, one accent color, no emojis, no particle backgrounds.
3. Every number shown (confidence, probability) has a tooltip explaining where it comes from.
4. Handle loading, empty and error states on every screen.
5. After changes, run the dev server and check the screen in the Antigravity browser before finishing.
