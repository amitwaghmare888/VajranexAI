# Session log: Graph physics fix (Obsidian feel)

Branch: `fix/graph-physics`, from `main` at `8c55e1f`. Nothing was merged, force-pushed or rewritten. `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched. Frontend and docs only; no backend change. The spec in the task was the plan (no separate approval step).

## Problem

Reported from real use: only dragging the Evidence hub made the graph react. Dragging a small node (phone, domain, organisation) moved that node alone, and it froze where it was dropped. Once the simulation had cooled, the graph felt static.

Measured on the old code before any change, with the new E2E (`graph-physics.e2e.ts`) on a case graph after the simulation had cooled: dragging the phone 150 px moved the Evidence node **14.1 px**, and the phone stayed **pinned** after release.

Causes found in `features/graph`:
1. `onNodeDragEnd` set `fx`/`fy`, so every dropped node was pinned. After a few drags the graph was rigid.
2. d3's default link force uses strength `1 / min(degree)` and moves each end in inverse proportion to its degree. A leaf on a hub with k links moves the hub by only `1 / (k + 1)` of each correction.
3. d3's centre force translates every node to keep the centroid fixed, so dragging one node shifts the rest the other way.
4. Hover was React state: every hover re-rendered the component and passed new accessor functions to ForceGraph2D.

force-graph already sets `alphaTarget(0.3)` and restarts the countdown on every drag event, and resets the target to 0 on release (the d3 way). That works after the simulation has fully cooled, because `d3AlphaMin` stays at 0. A non-zero `d3AlphaMin` would stop the engine on the first tick of a drag after cooling, so it is left unset on purpose.

## Commits

| Commit | What |
|---|---|
| `3a4d6a6` | `lib/forces.ts`: one documented `PHYSICS` block, the elastic link force, `configureForces`; `d3-force-3d` (already installed by force-graph) as a direct dependency with minimal types; unit tests. |
| `927a78b` | `force-graph-view.tsx` rewrite (release on drop, Shift+drag pin, double-click unpin, ref-based draw state with stable accessors), `applyPins`/`dropNode` in `graph-model.ts`, `usePins` shared with the inspector's Pin/Unpin button, pin marker in `draw.ts`, "Pinned" in the legend; unit tests. |
| `f9f9edb` | E2E: `graph-physics.e2e.ts`, shared helpers in `e2e/support.ts`, a read-only `window.__graphProbe()` for node positions; `graph-intel.e2e.ts` uses the helpers and waits for the 15 s cooldown. |
| this commit | DESIGN.md 9.7 wording and this log. |

## Design decisions

- **Release on drop, explicit pins.** A dropped node rejoins the simulation. Shift+drag pins it where it is dropped. The inspector has a Pin / Unpin button whose tooltip names both canvas gestures, and a double-click still unpins. Pins are React state (`usePins`) because the canvas and the inspector both need them. The case Graph tab and the global Graph page share one set between canvas and inspector. The entity profile and campaign graphs have no inspector, so `GraphExplorer` keeps its own set. A pinned node gets a small accent pin just outside its selection ring, and the legend shows "Pinned" once any node is pinned. The Physics switch still freezes every node and leaves the user's pins alone when it is turned back on.
- **Elastic link force instead of d3's default.** Each link has a constant strength of 0.7. Its correction splits evenly between the two ends, with one exception: an end with many links takes a capped share, so that its total load (degree × strength × share) stays at or below `maxLinkLoad` 2.5. Without the cap a hub with 20 leaves would overshoot and jitter at alpha 1. A leaf on a 10-link hub now moves the hub by 0.26 of each correction (d3: 0.09), and a leaf link stays at 0.5 / 0.5.
- **Forces** (`PHYSICS` in `lib/forces.ts`): link distance by relation (MENTIONS 45, PART_OF 70, others 55) plus both node radii; charge -180 with `distanceMax` 400; collide at radius + 4; `forceX`/`forceY` at 0.04 replace the centre force; `velocityDecay` 0.3 and `alphaDecay` 0.015 for a smooth, elastic settle; cooldown 15 s. The engine still stops completely when idle, and `autoPauseRedraw` stops redraws.
- **Big graphs (more than 300 nodes):** `warmupTicks` 80 and `alphaDecay` 0.03, as the spec asked. That alone was not enough. Profiling 2,000 nodes in Node showed about 40 ms per tick: charge about 27 ms, collide about 15 ms, links 0.1 ms. Big graphs therefore **skip the collide force** and run charge at Barnes-Hut **theta 1.5** (d3 default 0.9), which brings a tick to about 12 ms (the old forces took about 13 ms). At the zoom where 2,000 nodes are seen, charge alone keeps nodes apart.
- **First fit to view** after 240 ticks (about 4 s) instead of waiting for the engine to stop: the cooldown went from 8 s to 15 s, and the graph should not sit unfitted that long.
- **No React render on hover.** Hover, selection, highlight, toggles and pins live in one `DrawState` ref. `nodeCanvasObject`, `linkColor`, `linkWidth` and `linkCanvasObject` are stable `useCallback`s that read it, and the other accessors are module constants. A change repaints once through `repaint()` in `lib/layout.ts`: force-graph exposes no repaint method, so it sets the zoom to its current value, which marks the canvas dirty without moving the view. The zoom handler ignores those no-op events, so they never re-render React. A unit test checks that the four accessors keep their identity across a selection change. The inspector still updates on click selection.
- **Reduced motion.** The layout is still computed up front (300 warmup ticks, `cooldownTicks` 0). While a node is dragged, `cooldownTicks` goes to Infinity and `velocityDecay` is 0.6, so the neighbours follow without bouncing. On release the engine stops at once, with no settling animation.
- **Test probe.** `window.__graphProbe()` returns the drawn nodes' canvas positions and pinned state for the E2E. The app never reads it. The canvas is opaque, so this was the smallest way to assert that the hub moved.

## Tests and gates

- Frontend: `pnpm lint`, `pnpm typecheck`, `pnpm format:check` clean. `vitest` with 2 workers: 42 files, 184 tests passed.
- New unit tests:
  - `forces.test.ts`: the documented constants reach the forces, the centre force is removed, link distances by relation, the dense variant (no collide, theta 1.5, links carried over), the even split and hub cap, and a dragged leaf pulling its hub harder than d3 does.
  - `force-graph-view.test.tsx` (ForceGraph2D stubbed): physics props, stable accessors across selection, drag end releases the node, Shift+drag pins it, pinning keeps a node fixed and unpinning releases it with a reheat, click selects and double-click unpins, and reduced motion runs the simulation only while dragging.
  - `graph-inspector.test.tsx`: Pin and Unpin call `setPin`.
  - `graph-model.test.ts`: `applyPins` and `dropNode`.
- Backend gates were not rerun: no backend file changed.

## E2E

Production build served with `vite preview` (port 4173), proxying `/api` to a backend on port 8010. The backend ran against the scratch database `backend/var/graph-physics/vx.db` (migrated, demo accounts seeded with a generated password that was never printed) with `USE_FIXTURES=true`, LLM off, rules decisions and the SQLite graph. The dev database was not touched. The scratch database was recreated before the final run, because `graph-intel.e2e.ts` expects the phone in exactly 2 cases. Headless Edge, 1280×800.

Final results:
- `graph-intel.e2e.ts`: 2 of 2 passed.
- `graph-physics.e2e.ts`: 3 of 3 passed, in two consecutive runs.
- Zero console errors.

| Check (case graph, after the simulation cooled, leaf selected first) | Before | After (two runs) |
|---|---|---|
| Drag the phone 150 px: Evidence node moved | 14.1 px | 117.0 / 104.4 px |
| Drag the domain 150 px: Evidence node moved | not reached (the phone check failed first) | 106.1 / 93.9 px |
| Dropped node pinned after release | yes | no |
| Settled after release (no node moves 0.5 px in 500 ms) | n/a | 0.5 to 8.8 s (limit 15 s) |
| Shift+drag pins; the inspector's Unpin releases (dark and light) | n/a | passed |
| Reduced motion: Evidence moved while dragging; largest move in the second after release | n/a | 106.1 px; 0.00 px |

### FPS with the generated 2,000-node graph (2,665 edges)

Measured with a `requestAnimationFrame` counter. "Dragging" means one node dragged back and forth for 3 s.

| Run | Blank-page frame cap | Settled | Dragging a node |
|---|---|---|---|
| Old physics (before) | not measured | 35.3 | 36.2 |
| New forces with collide on big graphs | not measured | 14.6 | 14.8 (failed) |
| New forces, big graphs without collide and theta 1.5 | not measured | 38.9 | 37.2 |
| Same code, on battery | 30.3 | 29.5 / 29.8 | 30.3 / 29.9 |

During the session the laptop went onto battery, and headless Edge then capped even `about:blank` at 29.2 to 30.4 fps (`PowerOnline: False`, Balanced plan). The FPS test therefore measures the browser's cap first and requires dragging at **30 fps or more, or within 10 percent of the cap when the cap is lower**. On battery, dragging 2,000 nodes ran at the cap. An earlier run of the same forces, before the cap appeared (the cap was not measured then), reached 37.2 fps while dragging.

### Screenshots

In `.playwright-mcp/graph-physics/` (gitignored, local only):
- `phone-1-before-drag.png`, `phone-2-during-drag.png`, `phone-3-after-settle.png`
- `domain-1-before-drag.png`, `domain-2-during-drag.png`, `domain-3-after-settle.png`
- `pinned-dark.png`, `pinned-light.png`: page with the pin marker, the "Pinned" legend item and the inspector's Unpin
- `before/`: the same drag on the old physics

All servers started for the checks (backend on 8010, `vite preview` on 4173) were stopped, and both ports were confirmed free.

## TODOs (not in code)

- Unpinning reheats the whole simulation to alpha 1 (`d3ReheatSimulation` is the only reheat force-graph exposes). Equilibrium nodes barely move, but a gentler reheat would need access to the simulation's `alpha`.
- In dense case graphs (several cases sharing one phone) relation labels on the selected node's links overlap. That predates this change.

## Next steps

1. Open a PR from `fix/graph-physics` to `main` and merge it with a merge commit.
