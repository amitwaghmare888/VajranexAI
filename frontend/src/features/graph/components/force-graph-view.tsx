import { type RefObject, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d'

import {
  drawLinkLabel,
  drawNode,
  DENSE_NODES,
  type DrawState,
  SPARSE_NODES,
  linkColor,
} from '../lib/draw'
import { configureForces, PHYSICS } from '../lib/forces'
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
import type { Pins } from '../lib/use-pins'

export type GraphHandle = ForceGraphMethods<ForceNode, ForceLink>

const DOUBLE_CLICK_MS = 300
const noLabel = () => ''
const linkLabelsAfter = () => 'after' as const

function paintPointerArea(node: ForceNode, color: string, ctx: CanvasRenderingContext2D) {
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.arc(node.x ?? 0, node.y ?? 0, node.radius + 2, 0, 2 * Math.PI)
  ctx.fill()
}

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
 * The live graph canvas (react-force-graph-2d, d3-force with the `PHYSICS` forces). Dragging any
 * node pulls its neighbours; a dropped node rejoins the layout, Shift+drag pins it and a
 * double-click releases a pin. Hover lights the node, its links and neighbours and dims the
 * rest; click selects; relation labels show on the selected node's links. Hover, selection and
 * draw state live in refs read by stable accessors, so they repaint the canvas without a React
 * render. The simulation cools and stops; redraws pause when idle, when the tab is hidden or the
 * canvas is off-screen. Under reduced motion the layout is computed up front and a drag moves
 * the neighbours without settling afterwards.
 */
export default function ForceGraphView(props: ForceGraphViewProps) {
  const { data, graphRef, reducedMotion, pins, physics } = props
  const dense = data.nodes.length > DENSE_NODES
  const [dragging, setDragging] = useState(false)
  const live = useRef(props)
  const shift = useRef(false)
  const scene = useScene(props, live)
  const view = useRef({ k: 0, x: 0, y: 0 })
  const lastClick = useRef({ key: '', at: 0 })
  const ticks = useRef(0)
  const fitted = useRef(false)

  useLayoutEffect(() => {
    live.current = props
  })
  useShiftKey(shift, props.container)
  usePauseWhenHidden(graphRef, props.container)
  useProbe(data.nodes, graphRef)
  useEffect(() => {
    if (graphRef.current) configureForces(graphRef.current, dense)
  }, [graphRef, dense])
  useEffect(() => {
    if (applyPins(data.nodes, pins.pinned, !physics) && physics)
      graphRef.current?.d3ReheatSimulation()
  }, [data.nodes, pins.pinned, physics, graphRef])

  const handleClick = useCallback((node: ForceNode) => {
    const now = performance.now()
    const last = lastClick.current
    lastClick.current = { key: node.id, at: now }
    if (last.key === node.id && now - last.at < DOUBLE_CLICK_MS)
      live.current.pins.setPin(node.id, false)
    else live.current.onSelect(node.id)
  }, [])
  const handleDrag = useCallback(() => {
    if (live.current.reducedMotion) setDragging(true) // the simulation runs while dragging
  }, [])
  const handleDragEnd = useCallback((node: ForceNode) => {
    const { pins, physics } = live.current
    if (shift.current) pins.setPin(node.id, true)
    dropNode(node, shift.current || pins.pinned.has(node.id) || !physics)
    setDragging(false)
  }, [])
  const handleBackgroundClick = useCallback(() => {
    live.current.onSelect(null)
  }, [])
  const handleZoom = useCallback((t: { k: number; x: number; y: number }) => {
    const v = view.current
    if (t.k === v.k && t.x === v.x && t.y === v.y) return // a repaint, not a move
    view.current = t
    live.current.onViewChange()
  }, [])
  const fitOnce = useCallback(() => {
    if (fitted.current || !graphRef.current) return
    fitted.current = true
    fitView(graphRef.current)
  }, [graphRef])
  const handleTick = useCallback(() => {
    ticks.current += 1
    if (ticks.current === PHYSICS.fitAfterTicks) fitOnce()
  }, [fitOnce])
  const handleStop = useCallback(() => {
    fitOnce()
    live.current.onViewChange()
  }, [fitOnce])

  return (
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
      nodePointerAreaPaint={paintPointerArea}
      linkColor={scene.linkColor}
      linkWidth={scene.linkWidth}
      linkCanvasObjectMode={linkLabelsAfter}
      linkCanvasObject={scene.paintLinkLabel}
      autoPauseRedraw
      cooldownTime={PHYSICS.cooldownMs}
      cooldownTicks={reducedMotion && !dragging ? 0 : Infinity}
      warmupTicks={
        reducedMotion ? PHYSICS.reducedMotionWarmupTicks : dense ? PHYSICS.denseWarmupTicks : 0
      }
      d3AlphaDecay={dense ? PHYSICS.denseAlphaDecay : PHYSICS.alphaDecay}
      d3VelocityDecay={reducedMotion ? PHYSICS.reducedMotionVelocityDecay : PHYSICS.velocityDecay}
      onNodeHover={scene.hover}
      onNodeClick={handleClick}
      onNodeDrag={handleDrag}
      onNodeDragEnd={handleDragEnd}
      onBackgroundClick={handleBackgroundClick}
      onZoom={handleZoom}
      onEngineTick={handleTick}
      onEngineStop={handleStop}
    />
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

/** Track in `shift` whether Shift is held (Shift+drag pins the dropped node). */
function useShiftKey(shift: RefObject<boolean>, container: HTMLElement | null) {
  useEffect(() => {
    const track = (event: KeyboardEvent | PointerEvent) => {
      shift.current = event.shiftKey
    }
    window.addEventListener('keydown', track)
    window.addEventListener('keyup', track)
    container?.addEventListener('pointerdown', track, true)
    return () => {
      window.removeEventListener('keydown', track)
      window.removeEventListener('keyup', track)
      container?.removeEventListener('pointerdown', track, true)
    }
  }, [shift, container])
}

/** Pause the render loop while the tab is hidden or the canvas is scrolled out of view. */
function usePauseWhenHidden(
  graphRef: RefObject<GraphHandle | undefined>,
  canvas: HTMLElement | null,
) {
  const onScreen = useRef(true)
  useEffect(() => {
    const apply = () => {
      if (document.visibilityState === 'visible' && onScreen.current)
        graphRef.current?.resumeAnimation()
      else graphRef.current?.pauseAnimation()
    }
    const observer =
      canvas && typeof IntersectionObserver !== 'undefined'
        ? new IntersectionObserver(([entry]) => {
            onScreen.current = entry?.isIntersecting ?? true
            apply()
          })
        : undefined
    if (canvas) observer?.observe(canvas)
    document.addEventListener('visibilitychange', apply)
    return () => {
      observer?.disconnect()
      document.removeEventListener('visibilitychange', apply)
    }
  }, [graphRef, canvas])
}

/** A node as the end-to-end tests read it: its position in canvas pixels and whether it is fixed. */
export interface GraphProbeNode {
  id: string
  type: string
  x: number
  y: number
  pinned: boolean
}

/** `window.__graphProbe()` lists the drawn nodes for the end-to-end tests; the app never reads it. */
function useProbe(nodes: ForceNode[], graphRef: RefObject<GraphHandle | undefined>) {
  useEffect(() => {
    const host = window as Window & { __graphProbe?: () => GraphProbeNode[] }
    host.__graphProbe = () =>
      nodes.map((node) => ({
        id: node.id,
        type: node.type,
        ...(graphRef.current?.graph2ScreenCoords(node.x ?? 0, node.y ?? 0) ?? { x: 0, y: 0 }),
        pinned: node.fx !== undefined,
      }))
    return () => {
      delete host.__graphProbe
    }
  }, [nodes, graphRef])
}
