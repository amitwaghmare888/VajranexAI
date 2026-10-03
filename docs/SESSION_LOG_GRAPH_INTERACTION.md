# Session log: Graph interaction bugs (freeze, resets, unclickable nodes)

Branch: `fix/graph-interaction`, from `main` at `478e868` (the merge of `fix/graph-physics`). Nothing was merged, force-pushed or rewritten. `.env`, `legacy_kavach/` and `.agents/` were not touched. The spec in the task was the plan.

## Reported symptoms

From real use with `just dev`, on a case's Graph tab:
1. After 4 to 5 s the graph freezes and becomes static; after that it no longer reacts properly.
2. About every 6 s the graph goes back to its initial layout ("it gets refreshed").
3. Nodes cannot be clicked; only one big node responds.

## Phase 1: reproduction and measurement

### Setup

- Scratch database `backend/var/graph-interaction/vx.db` (migrated, demo accounts with a generated password that was never printed), backend on port 8010 with `USE_FIXTURES=true`, LLM off, rules decisions, SQLite graph. Six synthetic cases were run through the pipeline from the UI (`seedInteractionCases` in `e2e/support.ts`): two TechNova job scams sharing a phone, UPI ID and domain, a third case with the same phone, an SBI KYC phish, a Hindi digital arrest call and a genuine interview invite.
- A copy of the developer's own database (`backend/var/graph-interaction-devcopy/vx.db`, 11 cases, 54 graph nodes) with the developer's `.env` settings, to check the report on real data. The dev database itself was not opened for writing.
- Vite dev server (`pnpm dev`, as `just dev` runs it) and a production build served by `vite preview`. Headless Edge at 1440x900, also 1.25 device pixel ratio, and one headed run at 1536x730.
- Temporary instrumentation (removed in Phase 2): a `trace()` log in `window.__graphTrace` for mounts and unmounts of `GraphExplorer` and `ForceGraphView`, every `graphData` and `graph` identity change, renders with the measured size and loading flags, every TanStack Query cache event (fetch, invalidate, success) with its key, engine start and stop, alpha every 30 ticks (a no-op d3 force reads it), `pauseAnimation` and `resumeAnimation` with the IntersectionObserver ratio and `visibilityState`, every `zoomToFit` with its caller, hover, node and background clicks. A measurement spec (not committed) sampled every node's screen position each second for 90 s, and twice clicked every node at its centre after reading `document.elementFromPoint` there.
- Modes: idle (pointer away), user (a pointer wandering over the canvas, clicks with 2 px of movement between press and release, as a hand on a touchpad or mouse makes), actions (watchlist, type filter, tab switch).

Raw data and videos (90 s each, gitignored): `.playwright-mcp/graph-interaction/before/` (`*.json` traces and `*.webm`).

### Measurements

| Page (dev server unless noted) | Click at node centre, while moving (about 2 s) | Click at node centre after settling, 0 px movement | Same, 2 px movement |
|---|---|---|---|
| Case Graph tab | 9 of 19 | 21 of 21 | **0 of 21** |
| Global Graph page | 7 of 26 | not run | **0 of 29** |
| Entity profile local graph | 4 of 4 | not run | **0 of 4** |
| Campaign graph | 3 of 3 (3 covered) | not run | **0 of 6** |
| Case Graph tab, production build | 4 of 19 | not run | **0 of 21** |
| Global Graph page, production build | 5 of 27 | not run | **0 of 29** |
| Developer's data, case graph, headed, 1.25 DPR | 4 of 15 | not run | **0 of 15** |

Other measurements, the same on dev and production builds:
- **Cooling.** Alpha against time on the case graph: 0.99 at 0.9 s, 0.10 at 3.4 s, 0.041 at 4.4 s, 0.026 at 4.9 s, 0.011 at 5.9 s, 0.001 at 8.4 s. The engine stopped at 15 s (`cooldownTime`), and redraws paused.
- **Fit jump.** One `zoomToFit` per mount, from `onEngineTick` at tick 240 (4.0 to 5.5 s after mount). In that second every node moved about 140 px on screen (the largest sample after the first second).
- **Moving while clicked.** During the first 5 s, nodes moved a median of 62 to 77 px in the 400 ms of a hover-and-click.
- **Hit radius.** `radius + 2` graph units times the zoom: 8.2 to 17.4 CSS px on the case and global graphs.
- **Covering elements** at node centres (by `elementFromPoint`): the toolbar's depth slider (`input.w-16`) and scope buttons, the toolbar row (`div.flex.flex-wrap.items-center`, full width) and the legend (`div.flex.max-w-md`). In one run, a click meant for a node near the top hit the depth slider: the depth went from 2 to 3, the graph was refetched and every node jumped back to its seeded position.
- **Idle for 90 s, no input:** zero remounts after the first mount (development StrictMode mounts twice at load), zero `graphData` changes, one `zoomToFit`, no node moved after 16 s. No IntersectionObserver or visibility pause. Hover still fired after 60 s (16 hover events after 60 s in the user run). The graph queries were fetched once. The only polling was readiness and notifications every 30 s, which never touched a graph key. Two requests of the same case graph returned identical JSON, so TanStack Query's structural sharing keeps the `graph` object when a stale query refetches.
- **Actions (case Graph tab, settled first):**

| Action | Graph data | Largest node move in the next second |
|---|---|---|
| Add an identifier to the watchlist from the inspector | `['graph']` invalidated, case graph refetched, `graphData` replaced, every node re-seeded | 722.6 px |
| Hide one node type | `graphData` replaced (same node objects), force-graph reheated to alpha 1 | 133.2 px |
| Overview tab, back to Graph after 35 s | `GraphExplorer` and `ForceGraphView` unmounted and mounted again, nodes re-seeded, fit again at 4 s | 336.0 px |
| Local to Global scope | the workspace query has no placeholder, so the explorer showed its skeleton and unmounted the canvas | by code reading |

### Root causes

**Symptom 3, nodes cannot be clicked** (three causes, all measured):
1. force-graph (1.51.5) turns any press into a drag as soon as one `pointermove` arrives while a mouse button is down (`state.isPointerDragging = true` in its container `pointermove` listener), and then drops the click on `pointerup`. With 2 px of movement, 0 of 21 nodes could be selected on every page. A still click (as Playwright makes) works, which is why the earlier E2E passed.
2. force-graph hit-tests on a hidden "shadow" canvas that it repaints at most every 800 ms (`HOVER_CANVAS_THROTTLE_DELAY`). While nodes move (the first 5 s, the fit jump, after any reheat) the hit map is up to 800 ms behind the drawing, and a node that moved 60 px is no longer under its old hit area. Only slow nodes still match: the big hub in the middle, which is the "one big node" that responds.
3. Overlays and small targets: the toolbar row, depth slider and legend cover parts of the canvas, and leaf nodes have hit areas down to 8 px radius.

**Symptom 1, freeze after 4 to 5 s:** the layout cools to near zero by design. With `alphaDecay` 0.015 at 60 ticks per second, alpha is below 0.03 at 4.9 s, so nothing visibly moves after that. At the same moment the one-off `zoomToFit` (tick 240) jumps the whole view. From then on every click with any pointer movement is dropped (cause 1), so the graph "no longer reacts". Hover and drag still work.

**Symptom 2, resets:** every change of the data passed to ForceGraph2D rebuilds or reheats the layout:
- `toForceData` builds new node objects at seeded positions whenever the `graph` object changes, and `GraphExplorer` rebuilds it after a remount. Any refetch with different content does this: a watchlist change (which invalidates the whole `['graph']` key), depth, scope, or a new investigation.
- `filterGraph` returns new arrays on every filter change; force-graph treats a new `graphData` as a new graph and reheats to alpha 1 with its warmup ticks.
- Leaving the Graph tab unmounts the explorer; coming back seeds the layout again and fits again at 4 s.
- The scope switch shows a skeleton because the workspace query has no `placeholderData`, which unmounts the canvas.
- Each of these is followed by about 5 s of motion, the fit jump at about 4 s and then a still graph, which matches "it resets, moves and stops" on every action.

**Not found:** no periodic reset happened without input in 90 s on any page, build, device pixel ratio or data set (scratch and the developer's data), and no graph query polls. The 6 s period could not be reproduced without user input. It is most likely the cycle above (an action, a reset, about 5 s of motion and a fit jump), but this is an inference, not a measurement. Phase 2 removes every reset path found and adds an E2E that fails on any reset during 90 s of idle.

## Phase 2: fixes

All in `frontend/src/features/graph` unless noted. Every number is in the `PHYSICS` block in `lib/forces.ts`, with a comment.

### Clicks, hover and drag (symptom 3)

- **Own pointer handling** (`hooks/use-graph-pointer.ts`). force-graph's hit test (the 800 ms shadow canvas) and its click logic are switched off (`enablePointerInteraction` and `enableNodeDrag` false). Hover, click and drag now come from pointer handlers on the element around the canvas, and are hit-tested against the nodes' current positions, so a moving node is hit where it is drawn.
- **Hit area** (`lib/layout.ts`): `hitRadius = max(node radius, 12 / zoom)` in graph units, so at least 12 CSS px at any zoom. `nodeAt` picks the nearest node whose hit area contains the pointer, so the nearest node wins where areas overlap. The spec asked for this in `nodePointerAreaPaint`. That paint feeds the shadow canvas, which lags and can only make the last-drawn node win, so the same rule is applied in the hit test instead, and the unused pointer paint was removed.
- **Click versus drag:** a press that moves less than 4 px (`CLICK_TOLERANCE_PX`) is a click, even while nodes move. A press on a node never pans (`enablePanInteraction` is a function of the press). The pointer cursor is set over every node without a React render.
- **Overlays:** the toolbar row, legend and controls containers are `pointer-events-none`. Only the toolbar itself, the zoom buttons and the mini-map are `pointer-events-auto`. The legend and the truncated-graph notice let clicks through. The toolbar now hugs its controls (`w-fit`) instead of spanning the canvas.
- **Inspector:** `data-node-key` on the inspector, so the E2E checks exactly which node is selected (labels are not unique).

### No freeze (symptom 1)

- **A motion model we control** (`Motion` in `lib/forces.ts`). force-graph exposes neither d3's alpha nor alphaTarget, so the forces (links, charge, x/y) read `motion.energy`, and a `cooling` force, run last each tick, moves the energy toward its target: drag 0.3, ambient 0.01 or rest 0. force-graph's engine is kept ticking while the layout moves, and stops at rest (`restEnergy` 0.001, d3's alphaMin) 300 ms later, so redraws still pause when idle.
- **Drag after any idle:** the drag raises the energy to 0.3 at once and keeps the engine awake on every move. In the E2E, after 90 s of idle, five leaves in turn pulled their neighbour 40 to 109 px.
- **Long frames:** force-graph also stops the engine when one frame takes longer than its cooldown time. A 500 ms long task during the cool-down froze the layout at energy 0.043 (reproduced deterministically). The engine is now restarted whenever it stops before the layout is at rest (not under reduced motion, where the stop is intended).
- **Pause only when unseen:** `pauseAnimation` only when the tab is hidden or the canvas's intersection ratio is 0, and resume at once. Hit tests do not depend on the render loop, so a click works immediately after a background tab.
- **Fit once:** 80 warmup ticks before the first frame, then one fit to view on that frame. There is no fit jump at 4 s, and no fit on later engine stops; the Fit button is unchanged.

### Ambient life

- While the pointer is over the canvas, once the layout has cooled (energy at most 0.02), every free node wanders on its own slow loop (8 s) around the place it rested at. It is pulled by a spring (0.02) toward that place plus up to 3 graph units, and eases in over a quarter loop.
- A first version pushed velocity directly. At ambient energy the other forces barely hold a leaf, and nodes slid up to 61 px in 15 s, so the wander is anchored instead.
- The wander ends 10 s after the pointer leaves, when the tab is hidden, with the Physics switch off and under reduced motion. A drag or reheat lets go of the anchors, which are taken again once the layout cools.

### No resets (symptom 2)

- **Identity-preserving data** (`mergeForceData` in `lib/graph-model.ts`, `hooks/use-stable-data.ts`). New data is folded into the drawn data by key: node and link objects are reused, so x, y, vx, vy and pins carry over, and they take the new details. Only new nodes keep their seeded position. With the same keys, the previous object is returned and force-graph sees no new graph. This applies to the full data and again to the filtered data.
- **Watchlist:** the ring comes from the API graph (`watchlisted` from `graph.nodes`), so a watchlist change redraws one ring and does not relayout.
- **Loading:** `useLastDefined` keeps the graph on screen while another one loads (the Local/Global switch no longer shows the skeleton or unmounts the canvas). `useElementSize` ignores transient 0 sizes.
- **Real content changes** (filter, depth, new nodes) keep every existing node object and reheat gently (energy 0.3) instead of reseeding.
- **Queries:** no graph query polls; `refetchOnWindowFocus` is already off for every query in `app/query-client.ts`, so it was not repeated per query.

### Test probe

`window.__graphProbe()` moved to `lib/probe.ts`. It exists only when `import.meta.env.DEV` or `VITE_GRAPH_PROBE=1` (test builds). It reports nodes (screen position, hit radius in CSS px, pinned), the counts of canvas mounts, new data objects and automatic fits, and the energy. `pnpm build` now runs `scripts/check-bundle.mjs`, which fails when `__graphProbe` is in the bundle; it was checked to fail on a probe build.

## Phase 3: tests

- **Unit** (Vitest, 2 workers): 42 files, 198 tests passed.
  - `graph-model.test.ts`: the merge keeps the same object for detail-only changes, carries x, y, vx, vy and pins by key, and seeds only new nodes.
  - `layout.test.ts`: the 12 px screen-space hit radius at any zoom, nearest-wins, and the click-versus-drag threshold.
  - `forces.test.ts`: forces driven by the motion energy and not the simulation alpha, cooling last and toward its target, and a bounded, slow wander only while ambient and cool.
  - `force-graph-view.test.tsx`: a click with 3 px of movement selects; 12 px reach; the pointer cursor; no pan from a node; drag, release and Shift pin; double-click unpin; restart after a premature stop; no ambient under reduced motion.
- **E2E** `e2e/graph-interaction.e2e.ts`, against a production build with `VITE_GRAPH_PROBE=1` (`vite preview`) and a fresh scratch database (`backend/var/graph-interaction-gates/vx.db`, the six cases investigated by `seedInteractionCases`), 1440x900:
  - Case Graph tab and global Graph page: 90 s of idle with zero remounts, zero new data objects, one fit, and a largest jump of 0.01 px per second once at rest. Every visible node clicked at its centre with 2 px of pointer movement, before the idle, after it and after the drags. Hover after the idle (pointer cursor, highlight drawn). Five different leaves dragged 150 px.
  - A 500 ms long task during the cool-down: the layout still reaches rest.
  - Ambient: from rest, the pointer resting on the canvas for 15 s; 12 s after it leaves, nothing moves; a hidden tab for 10 s, then a click selects at once.
- **Gate run** (fresh database, mains power, headless Edge, each spec once): graph-intel 2/2, graph-interaction 4/4, graph-physics 3/3. 9 passed.

| Measurement | Before | After (gate run) |
|---|---|---|
| Nodes selected by a centre click with 2 px movement, settled (case / global) | 0 of 21 / 0 of 29 | all; 0 missed in 3 sweeps per page |
| Same while the layout is still moving | 4 to 9 of 19 | 0 missed |
| Remounts / new data objects / fits in 90 s idle | 0 / 0 / 1 (fit jumped every node about 140 px at 4 to 5 s) | 0 / 0 / 1 (on the first frame) |
| Largest move after rest, per second | 0 px (frozen) | 0.01 px (case and global) |
| Adding a watchlist entry | every node re-seeded, 722.6 px | data object unchanged; about 7 px view pan from the dialog toggling the page scrollbar (not a relayout) |
| Leaving the tab and coming back / Local to Global | remount, re-seed, fit again | Local/Global keeps the canvas mounted; leaving the tab still remounts (the graph is not visible then) |
| A 500 ms long task while cooling | (not measured before) | the layout still reaches rest (the first version of the fix froze at 0.043) |
| Drag a leaf after 90 s idle: neighbour moved | 14.1 px in the physics session before its fix | 39.8 to 109.1 px (case and global, 5 leaves each) |
| Ambient with the pointer resting (15 s) | none | at most 2.66 px drift, 0.043 px per frame; 0 px/frame 12 s after leaving |
| graph-physics drags (Evidence moved) | 117.0 / 104.4 px | 115.3 / 107.9 px |
| FPS, 2,000 nodes (graph-intel settling / idle / panning; graph-physics dragging) | (physics session) 37.2 dragging | 60.3 / 60.1 / 60.3; 60.4 dragging |

Evidence in `.playwright-mcp/graph-interaction/` (gitignored, local only): `before/*.json` traces and 90 s videos; `after/case-graph-90s.webm`, `global-graph-90s.webm`, `long-task.webm`, `ambient-and-background-tab.webm`, and 1440 px screenshots of the case and campaign graphs in dark and light.

The temporary instrumentation (`lib/trace.ts`, the query-cache subscriber and the measurement spec) was removed before the fix commits; it never reached a commit. All servers started in this session (backends on 8010 and 8011, Vite on 5173 and 5174, `vite preview` on 4173) were stopped and the ports confirmed free. The developer's database was only copied, never written.

## Notes

- `graph-intel` and `graph-physics` now find the canvas with `graphCanvas()` (`.force-graph-container canvas`): the mini-map is also a canvas and can render first, which made `locator('canvas').first()` racy.
- During the session the laptop was on battery for one gate run: the 2,000-node test then ran at the browser's 30 fps cap (30.3 on a blank page, 30.3 dragging) and passed under its cap rule. The final gate run was on mains power.
- Editing files with PowerShell `Get-Content`/`Set-Content` in Windows PowerShell 5.1 double-encoded UTF-8 (`·` became `Â·`) and added a BOM in some test files; they were repaired before any commit.

## Next steps

1. Open a PR from `fix/graph-interaction` to `main` and merge it with a merge commit.
