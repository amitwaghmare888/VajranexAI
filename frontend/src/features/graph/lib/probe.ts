import { type RefObject, useEffect } from 'react'

import type { Motion } from './forces'
import type { ForceNode } from './graph-model'
import { hitRadius } from './layout'

/**
 * `window.__graphProbe()` for the end-to-end tests: the drawn nodes in canvas pixels and what
 * happened to the canvas so far. Only in development and in test builds (`VITE_GRAPH_PROBE=1`);
 * a production build compiles it out (`scripts/check-bundle.mjs` checks this).
 */
const enabled = import.meta.env.DEV || import.meta.env.VITE_GRAPH_PROBE === '1'

const counts = { mounts: 0, dataChanges: 0, fits: 0 }

/** Count a canvas mount, a new `graphData` or a fit to view. */
export function countProbe(event: keyof typeof counts): void {
  if (enabled) counts[event] += 1
}
/** A node as the end-to-end tests read it (canvas pixels). */
export interface ProbeNode {
  id: string
  type: string
  x: number
  y: number
  /** Hit radius in CSS pixels. */
  hit: number
  pinned: boolean
}

interface View {
  graph2ScreenCoords(x: number, y: number): { x: number; y: number }
  zoom(): number
}

export function useProbe(
  nodes: ForceNode[],
  graphRef: RefObject<View | undefined>,
  motion: RefObject<Motion>,
): void {
  useEffect(() => {
    if (!enabled) return
    const host = window as Window & {
      __graphProbe?: () => { nodes: ProbeNode[]; energy: number } & typeof counts
    }
    host.__graphProbe = () => {
      const view = graphRef.current
      const k = view?.zoom() ?? 1
      return {
        ...counts,
        energy: motion.current.energy,
        nodes: nodes.map((node) => ({
          id: node.id,
          type: node.type,
          ...(view?.graph2ScreenCoords(node.x ?? 0, node.y ?? 0) ?? { x: 0, y: 0 }),
          hit: hitRadius(node, k) * k,
          pinned: node.fx !== undefined,
        })),
      }
    }
    return () => {
      delete host.__graphProbe
    }
  }, [nodes, graphRef, motion])
}
