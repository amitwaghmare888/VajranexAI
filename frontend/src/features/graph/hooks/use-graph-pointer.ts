import { type PointerEvent, type RefObject, useCallback, useEffect, useMemo, useRef } from 'react'

import { type Motion, PHYSICS, reheat } from '../lib/forces'
import type { ForceNode } from '../lib/graph-model'
import { isClick, nodeAt } from '../lib/layout'

interface Point {
  x: number
  y: number
}

interface View {
  screen2GraphCoords(x: number, y: number): Point
  zoom(): number
}

export interface PointerOptions {
  view: RefObject<View | undefined>
  motion: RefObject<Motion>
  /** The drawn nodes, read when the pointer moves. */
  nodes: () => readonly ForceNode[]
  /** Whether the pointer may start the ambient drift (physics on, no reduced motion). */
  ambientAllowed: () => boolean
  /** Keep force-graph's engine ticking (it stops on its own once the layout is at rest). */
  wake: () => void
  onHover: (node: ForceNode | null) => void
  /** A press and release that moved less than `CLICK_TOLERANCE_PX`: a node, or the background. */
  onClick: (node: ForceNode | null) => void
  onDragStart: () => void
  onDrop: (node: ForceNode, shift: boolean) => void
}

interface Press {
  node: ForceNode | undefined
  start: Point
  /** Node centre minus the pointer, in graph units: the node keeps its grip point. */
  offset: Point
  dragging: boolean
}

function local(event: PointerEvent<HTMLElement>): Point {
  const box = event.currentTarget.getBoundingClientRect()
  return { x: event.clientX - box.left, y: event.clientY - box.top }
}

/**
 * Hover, click and drag on the graph canvas, hit-tested against the nodes' current positions
 * (`nodeAt`: nearest node, at least 12 px of reach). force-graph's own hit test reads a hidden
 * canvas repainted at most every 800 ms and drops a click after any pointer movement, so both
 * are off and these handlers go on the element around the canvas. A press on a node never pans
 * (`canPan`). The pointer over the canvas also keeps the layout gently alive (ambient drift)
 * until `PHYSICS.ambientLingerMs` after it leaves. No React render on hover.
 */
export function useGraphPointer(options: PointerOptions) {
  const live = useRef(options)
  const press = useRef<Press | null>(null)
  const hovered = useRef<ForceNode | null>(null)
  const linger = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => {
    live.current = options
  })
  useEffect(
    () => () => {
      clearTimeout(linger.current)
    },
    [],
  )

  const toGraph = useCallback(
    (at: Point) => live.current.view.current?.screen2GraphCoords(at.x, at.y),
    [],
  )
  const pick = useCallback(
    (at: Point) => {
      const point = toGraph(at)
      const view = live.current.view.current
      return point && view ? nodeAt(live.current.nodes(), point, view.zoom()) : undefined
    },
    [toGraph],
  )
  const startAmbient = useCallback(() => {
    clearTimeout(linger.current)
    const motion = live.current.motion.current
    if (motion.ambient || !live.current.ambientAllowed()) return
    motion.ambient = true
    reheat(motion, PHYSICS.ambientEnergy)
    live.current.wake()
  }, [])
  const hover = useCallback((target: HTMLElement, node: ForceNode | null) => {
    if (node === hovered.current) return
    hovered.current = node
    target.style.cursor = node ? 'pointer' : ''
    live.current.onHover(node)
  }, [])

  return useMemo(
    () => ({
      canPan: () => !press.current?.node,
      handlers: {
        onPointerDown(event: PointerEvent<HTMLElement>) {
          if (event.button !== 0) return
          const start = local(event)
          const node = pick(start)
          const point = toGraph(start) ?? start
          press.current = {
            node,
            start,
            offset: node ? { x: (node.x ?? 0) - point.x, y: (node.y ?? 0) - point.y } : start,
            dragging: false,
          }
          if (node) event.currentTarget.setPointerCapture(event.pointerId)
        },
        onPointerMove(event: PointerEvent<HTMLElement>) {
          const at = local(event)
          const current = press.current
          startAmbient()
          if (!current) {
            hover(event.currentTarget, pick(at) ?? null)
            return
          }
          const { node } = current
          if (!node) return // panning the background
          if (!current.dragging) {
            if (isClick(current.start, at)) return
            current.dragging = true
            event.currentTarget.style.cursor = 'grabbing'
            live.current.onDragStart()
          }
          const point = toGraph(at)
          if (!point) return
          node.fx = node.x = point.x + current.offset.x
          node.fy = node.y = point.y + current.offset.y
          live.current.wake()
        },
        onPointerUp(event: PointerEvent<HTMLElement>) {
          const current = press.current
          press.current = null
          if (!current) return
          if (current.dragging && current.node) live.current.onDrop(current.node, event.shiftKey)
          else if (isClick(current.start, local(event))) live.current.onClick(current.node ?? null)
          hovered.current = null
          hover(event.currentTarget, pick(local(event)) ?? null)
        },
        onPointerCancel() {
          const current = press.current
          press.current = null
          if (current?.dragging && current.node) live.current.onDrop(current.node, false)
        },
        onPointerEnter: startAmbient,
        onPointerLeave(event: PointerEvent<HTMLElement>) {
          if (!press.current) hover(event.currentTarget, null)
          clearTimeout(linger.current)
          linger.current = setTimeout(() => {
            const motion = live.current.motion.current
            motion.ambient = false
            // Only ambient energy left: stop now rather than coast to rest.
            if (motion.energy <= 2 * PHYSICS.ambientEnergy) motion.energy = 0
          }, PHYSICS.ambientLingerMs)
        },
      },
    }),
    [hover, pick, startAmbient, toGraph],
  )
}
