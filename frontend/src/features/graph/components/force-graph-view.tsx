import { type RefObject, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d'

import { useGraphPointer } from '../hooks/use-graph-pointer'
import {
  drawLinkLabel,
  drawNode,
  DENSE_NODES,
  type DrawState,
  SPARSE_NODES,
  linkColor,
} from '../lib/draw'
import {
  configureForces,
  createMotion,
  isMoving,
  type Motion,
  PHYSICS,
  reheat,
} from '../lib/forces'
import {
  applyPins,
  dropNode,
  type ForceData,
  type ForceLink,
  type ForceNode,
  highlightOf,
} from '../lib/graph-model'
import { fitView, repaint } from '../lib/layout'
import type { GraphPalette } from '../lib/palette'
import { countProbe, useProbe } from '../lib/probe'
import type { Pins } from '../lib/use-pins'

export type GraphHandle = ForceGraphMethods<ForceNode, ForceLink>

const DOUBLE_CLICK_MS = 300
const noLabel = () => ''
const linkLabelsAfter = () => 'after' as const

interface ForceGraphViewProps {
  data: ForceData
  width: number
  height: number
  palette: GraphPalette
  selected: string | null
  onSelect: (key: string | null) => void
  showLabels: boolean
  physics: boolean
  reducedMotion: boolean
  watchlisted: ReadonlySet<string>
  pins: Pins
  graphRef: RefObject<GraphHandle | undefined>
  /** The element holding the canvas (paused while it is off-screen). */
  container: HTMLElement | null
  /** Called when the view moves (zoom, pan, layout), for the mini-map. */
  onViewChange: () => void
}

/**
 * The live graph canvas (react-force-graph-2d, d3-force with the `PHYSICS` forces driven by a
 * `Motion`). Dragging any node pulls its neighbours; a dropped node rejoins the layout,
 * Shift+drag pins it and a double-click releases a pin. Hover lights the node, its links and
 * neighbours and dims the rest; click selects; relation labels show on the selected node's
 * links. Pointer handling is `useGraphPointer`. Hover, selection and draw state live in refs
 * read by stable accessors, so they repaint the canvas without a React render. The layout fits
 * to view once, on its first frame; it cools to rest and stops, but drifts gently while the
 * pointer is over it. Redraws pause when idle, when the tab is hidden or the canvas is entirely
 * off-screen. Under reduced motion the layout is computed up front and a drag moves the
 * neighbours without settling afterwards.
 */
export default function ForceGraphView(props: ForceGraphViewProps) {
  const { data, graphRef, reducedMotion, pins, physics } = props
  const dense = data.nodes.length > DENSE_NODES
  const [dragging, setDragging] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const live = useRef(props)
  const motion = useRef<Motion>(createMotion())
  const scene = useScene(props, live)
  const view = useRef({ k: 0, x: 0, y: 0 })
  const lastClick = useRef({ key: '', at: 0 })
  const fitted = useRef(false)
  const shownData = useRef(data)

  useLayoutEffect(() => {
    live.current = props
  })
  usePauseWhenHidden(graphRef, props.container, motion)
  useProbe(data.nodes, graphRef, motion)
  useEffect(() => {
    countProbe('mounts')
  }, [])
  useEffect(() => {
    countProbe('dataChanges')
    if (shownData.current === data) return
    shownData.current = data // new content: let the new and the moved nodes find their place
    reheat(motion.current, PHYSICS.dragEnergy)
  }, [data])
  // Before force-graph's first layout pass (debounced 1 ms), so the warmup uses these forces.
  useLayoutEffect(() => {
    if (graphRef.current) configureForces(graphRef.current, motion.current, dense)
  }, [graphRef, dense])
  useEffect(() => {
    if (!physics || reducedMotion) motion.current.ambient = false
  }, [physics, reducedMotion])

  const wake = useCallback(() => {
    graphRef.current?.d3ReheatSimulation() // restarts force-graph's countdown; `motion` sets the energy
  }, [graphRef])
  useEffect(() => {
    if (applyPins(data.nodes, pins.pinned, !physics) && physics) {
      reheat(motion.current, PHYSICS.dragEnergy)
      wake()
    }
  }, [data.nodes, pins.pinned, physics, wake])

  const pointer = useGraphPointer({
    view: graphRef,
    motion,
    nodes: () => live.current.data.nodes,
    ambientAllowed: () => live.current.physics && !live.current.reducedMotion,
    wake,
    onHover: scene.hover,
    onClick: (node) => {
      if (!node) {
        live.current.onSelect(null)
        return
      }
      const now = performance.now()
      const last = lastClick.current
      lastClick.current = { key: node.id, at: now }
      if (last.key === node.id && now - last.at < DOUBLE_CLICK_MS)
        live.current.pins.setPin(node.id, false)
      else live.current.onSelect(node.id)
    },
    onDragStart: () => {
      motion.current.dragging = true
      reheat(motion.current, PHYSICS.dragEnergy)
      if (live.current.reducedMotion) setDragging(true) // the simulation runs while dragging
    },
    onDrop: (node, shift) => {
      const { pins: current, physics: on } = live.current
      if (shift) current.setPin(node.id, true)
      dropNode(node, shift || current.pinned.has(node.id) || !on)
      motion.current.dragging = false
      setDragging(false)
      wake()
    },
  })

  const handleZoom = useCallback((t: { k: number; x: number; y: number }) => {
    const v = view.current
    if (t.k === v.k && t.x === v.x && t.y === v.y) return // a repaint, not a move
    view.current = t
    live.current.onViewChange()
  }, [])
  const fitOnce = useCallback(() => {
    if (fitted.current || !graphRef.current) return
    fitted.current = true
    countProbe('fits')
    fitView(graphRef.current)
    setLoaded(true)
  }, [graphRef])
  const handleTick = useCallback(() => {
    fitOnce() // the first frame, after the warmup ticks
    if (isMoving(motion.current)) wake()
  }, [fitOnce, wake])
  const handleStop = useCallback(() => {
    // force-graph also stops when one frame takes longer than `cooldownTime` (a long task, a
    // GC pause): a layout still moving would freeze mid-way. Under reduced motion the stop is
    // the point (the layout was computed up front).
    if (isMoving(motion.current) && !live.current.reducedMotion) {
      wake()
      return
    }
    fitOnce()
    live.current.onViewChange()
  }, [fitOnce, wake])

  return (
    <div {...pointer.handlers}>
      <ForceGraph2D<ForceNode, ForceLink>
        ref={graphRef}
        graphData={data}
        width={props.width}
        height={props.height}
        backgroundColor="rgba(0,0,0,0)"
        nodeId="id"
        nodeVal="radius"
        nodeRelSize={1}
        nodeLabel={noLabel}
        nodeCanvasObject={scene.paintNode}
        linkColor={scene.linkColor}
        linkWidth={scene.linkWidth}
        linkCanvasObjectMode={linkLabelsAfter}
        linkCanvasObject={scene.paintLinkLabel}
        enablePointerInteraction={false}
        enableNodeDrag={false}
        enablePanInteraction={pointer.canPan}
        autoPauseRedraw
        cooldownTime={PHYSICS.stopDelayMs}
        cooldownTicks={reducedMotion && !dragging ? 0 : Infinity}
        warmupTicks={
          reducedMotion ? PHYSICS.reducedMotionWarmupTicks : loaded ? 0 : PHYSICS.warmupTicks
        }
        d3VelocityDecay={reducedMotion ? PHYSICS.reducedMotionVelocityDecay : PHYSICS.velocityDecay}
        onZoom={handleZoom}
        onEngineTick={handleTick}
        onEngineStop={handleStop}
      />
    </div>
  )
}

/**
 * The draw state (palette, selection, hover, highlight, toggles, pins) in a ref, with stable
 * accessors that read it. A change repaints the canvas once; hover never renders React.
 */
function useScene(props: ForceGraphViewProps, live: RefObject<ForceGraphViewProps>) {
  const { data, palette, selected, showLabels, watchlisted, pins, graphRef } = props
  const draw = useRef<DrawState | null>(null)
  const hovered = useRef<string | null>(null)
  const dense = data.nodes.length > DENSE_NODES
  const sparse = data.nodes.length <= SPARSE_NODES

  useLayoutEffect(() => {
    draw.current = {
      palette,
      lit: highlightOf(hovered.current ?? selected, data.links),
      selected,
      hovered: hovered.current,
      showLabels,
      dense,
      sparse,
      watchlisted,
      pinned: pins.pinned,
    }
    repaint(graphRef.current)
  }, [palette, selected, showLabels, dense, sparse, watchlisted, pins.pinned, data, graphRef])

  const hover = useCallback(
    (node: ForceNode | null) => {
      hovered.current = node?.id ?? null
      const state = draw.current
      if (!state) return
      const lit = highlightOf(hovered.current ?? state.selected, live.current.data.links)
      draw.current = { ...state, hovered: hovered.current, lit }
      repaint(graphRef.current)
    },
    [live, graphRef],
  )
  const paintNode = useCallback((node: ForceNode, ctx: CanvasRenderingContext2D, k: number) => {
    if (draw.current) drawNode(node, ctx, k, draw.current)
  }, [])
  const paintLinkLabel = useCallback(
    (link: ForceLink, ctx: CanvasRenderingContext2D, k: number) => {
      if (draw.current) drawLinkLabel(link, ctx, k, draw.current)
    },
    [],
  )
  const color = useCallback(
    (link: ForceLink) => (draw.current ? linkColor(link, draw.current) : 'transparent'),
    [],
  )
  const width = useCallback(
    (link: ForceLink) => (draw.current?.lit.links.has(link.id) ? 1.5 : 1),
    [],
  )
  return { hover, paintNode, paintLinkLabel, linkColor: color, linkWidth: width }
}

/**
 * Pause the render loop while the tab is hidden or no part of the canvas is on screen
 * (intersection ratio 0), and resume as soon as it is visible. Hiding also ends the ambient
 * drift.
 */
function usePauseWhenHidden(
  graphRef: RefObject<GraphHandle | undefined>,
  canvas: HTMLElement | null,
  motion: RefObject<Motion>,
) {
  const onScreen = useRef(true)
  useEffect(() => {
    const apply = () => {
      if (document.visibilityState === 'visible' && onScreen.current) {
        graphRef.current?.resumeAnimation()
        return
      }
      motion.current.ambient = false
      graphRef.current?.pauseAnimation()
    }
    const observer =
      canvas && typeof IntersectionObserver !== 'undefined'
        ? new IntersectionObserver(([entry]) => {
            onScreen.current = (entry?.intersectionRatio ?? 1) > 0
            apply()
          })
        : undefined
    if (canvas) observer?.observe(canvas)
    document.addEventListener('visibilitychange', apply)
    return () => {
      observer?.disconnect()
      document.removeEventListener('visibilitychange', apply)
    }
  }, [graphRef, canvas, motion])
}
