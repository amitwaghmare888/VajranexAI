/** Layout constants and helpers for the force graph (kept out of the component for tests). */

// Obsidian-like spacing: d3's defaults (link 30, charge -30) pack nodes so tightly that a fit
// zooms in to about 5x and draws oversized nodes.
export const LINK_DISTANCE = 60
export const CHARGE_STRENGTH = -120
// Fit to view never zooms in further than this: a small graph stays small and airy.
export const MAX_FIT_ZOOM = 2
// Room for the toolbar (top) and legend (bottom) floating over the canvas.
export const FIT_PADDING = 110

interface Fittable {
  zoomToFit(durationMs?: number, padding?: number): unknown
  zoom(): number
  zoom(scale: number, durationMs?: number): unknown
}

/** Fit every node in view, but never closer than `MAX_FIT_ZOOM`. */
export function fitView(graph: Fittable): void {
  graph.zoomToFit(0, FIT_PADDING)
  if (graph.zoom() > MAX_FIT_ZOOM) graph.zoom(MAX_FIT_ZOOM)
}

interface ForceLike {
  distance?: (value: number) => unknown
  strength?: (value: number) => unknown
}

interface WithForces {
  d3Force(name: string): unknown
}

/** Spread the layout: longer links and a stronger repulsion than d3's defaults. */
export function spreadLayout(graph: WithForces): void {
  ;(graph.d3Force('link') as ForceLike | undefined)?.distance?.(LINK_DISTANCE)
  ;(graph.d3Force('charge') as ForceLike | undefined)?.strength?.(CHARGE_STRENGTH)
}
