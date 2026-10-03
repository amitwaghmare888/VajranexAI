/** View helpers for the force graph (kept out of the component for tests). */
import type { ForceNode } from './graph-model'

// Every node can be hit within at least this many CSS pixels of its centre, at any zoom.
export const MIN_HIT_PX = 12
// A press that moves less than this (CSS pixels) before release is a click, not a drag.
export const CLICK_TOLERANCE_PX = 4

interface Point {
  x: number
  y: number
}

/** A node's hit radius in graph units at zoom `scale`: its drawn radius, or 12 px on screen. */
export function hitRadius(node: ForceNode, scale: number): number {
  return Math.max(node.radius, MIN_HIT_PX / scale)
}

/** The node nearest to `point` (graph units) whose hit area contains it, if any. */
export function nodeAt(
  nodes: readonly ForceNode[],
  point: Point,
  scale: number,
): ForceNode | undefined {
  let best: ForceNode | undefined
  let bestDistance = Infinity
  for (const node of nodes) {
    const distance = Math.hypot((node.x ?? 0) - point.x, (node.y ?? 0) - point.y)
    if (distance <= hitRadius(node, scale) && distance < bestDistance) {
      best = node
      bestDistance = distance
    }
  }
  return best
}

/** Whether a press from `down` to `up` (CSS pixels) is a click rather than a drag. */
export function isClick(down: Point, up: Point): boolean {
  return Math.hypot(up.x - down.x, up.y - down.y) < CLICK_TOLERANCE_PX
}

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
