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
