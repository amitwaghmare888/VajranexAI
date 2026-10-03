/** View helpers for the force graph (kept out of the component for tests). */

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

/**
 * Repaint the canvas once, without a React render. force-graph pauses redraws while idle and
 * exposes no repaint method; setting the zoom to its current value marks the canvas dirty
 * (the view does not move).
 */
export function repaint(graph: Pick<Fittable, 'zoom'> | undefined): void {
  graph?.zoom(graph.zoom())
}
