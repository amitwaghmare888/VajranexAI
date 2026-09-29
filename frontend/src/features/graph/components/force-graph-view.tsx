import { type RefObject, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d'

import {
  drawLinkLabel,
  drawNode,
  DENSE_NODES,
  type DrawState,
  SPARSE_NODES,
  linkColor,
} from '../lib/draw'
import {
  type ForceData,
  type ForceLink,
  type ForceNode,
  freezeLayout,
  highlightOf,
} from '../lib/graph-model'
import { fitView, spreadLayout } from '../lib/layout'
import type { GraphPalette } from '../lib/palette'

export type GraphHandle = ForceGraphMethods<ForceNode, ForceLink>

const DOUBLE_CLICK_MS = 300
const COOLDOWN_MS = 8_000 // the simulation stops (and stops using CPU) after this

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
  graphRef: RefObject<GraphHandle | undefined>
  /** The element holding the canvas (paused while it is off-screen). */
  container: HTMLElement | null
  /** Called when the view moves (zoom, pan, layout), for the mini-map. */
  onViewChange: () => void
}

/**
 * The live graph canvas (react-force-graph-2d, d3-force). Drag a node and the rest reacts; drag
 * end pins it and a double-click releases it. Hover lights the node, its links and neighbours
 * and dims the rest; click selects; relation labels show on the selected node's links. The
 * simulation cools and stops; redraws pause when idle, when the tab is hidden or the canvas is
 * off-screen. Under reduced motion the layout is computed up front and never animates.
 */
export default function ForceGraphView(props: ForceGraphViewProps) {
  const { data, graphRef, selected, onSelect, physics, reducedMotion, onViewChange } = props
  const [hovered, setHovered] = useState<string | null>(null)
  const pinnedByUser = useRef(new Set<string>())
  const lastClick = useRef({ key: '', at: 0 })
  const fitted = useRef(false)
  const dense = data.nodes.length > DENSE_NODES
  const sparse = data.nodes.length <= SPARSE_NODES
  const lit = useMemo(() => highlightOf(hovered ?? selected, data.links), [hovered, selected, data])
  const state: DrawState = {
    palette: props.palette,
    lit,
    selected,
    hovered,
    showLabels: props.showLabels,
    dense,
    sparse,
    watchlisted: props.watchlisted,
  }

  usePauseWhenHidden(graphRef, props.container)
  useEffect(() => {
    if (graphRef.current) spreadLayout(graphRef.current)
  }, [graphRef])
  useFreeze(data.nodes, physics, pinnedByUser, graphRef)

  const handleClick = useCallback(
    (node: ForceNode) => {
      const now = performance.now()
      if (lastClick.current.key === node.id && now - lastClick.current.at < DOUBLE_CLICK_MS) {
        pinnedByUser.current.delete(node.id)
        node.fx = undefined
        node.fy = undefined
        graphRef.current?.d3ReheatSimulation()
      } else {
        onSelect(node.id)
      }
      lastClick.current = { key: node.id, at: now }
    },
    [graphRef, onSelect],
  )

  return (
    <ForceGraph2D<ForceNode, ForceLink>
      ref={graphRef}
      graphData={data}
      width={props.width}
      height={props.height}
      backgroundColor="rgba(0,0,0,0)"
      nodeId="id"
      nodeVal={(node) => node.radius}
      nodeRelSize={1}
      nodeLabel={() => ''}
      nodeCanvasObject={(node, ctx, scale) => {
        drawNode(node, ctx, scale, state)
      }}
      nodePointerAreaPaint={(node, color, ctx) => {
        ctx.fillStyle = color
        ctx.beginPath()
        ctx.arc(node.x ?? 0, node.y ?? 0, node.radius + 2, 0, 2 * Math.PI)
        ctx.fill()
      }}
      linkColor={(link) => linkColor(link, state)}
      linkWidth={(link) => (lit.links.has(link.id) ? 1.5 : 1)}
      linkCanvasObjectMode={() => 'after'}
      linkCanvasObject={(link, ctx, scale) => {
        drawLinkLabel(link, ctx, scale, state)
      }}
      autoPauseRedraw
      cooldownTime={COOLDOWN_MS}
      cooldownTicks={reducedMotion ? 0 : Infinity}
      warmupTicks={reducedMotion ? 300 : dense ? 60 : 0}
      d3AlphaDecay={dense ? 0.05 : 0.0228}
      onNodeHover={(node) => {
        setHovered(node?.id ?? null)
      }}
      onNodeClick={handleClick}
      onNodeDragEnd={(node) => {
        node.fx = node.x
        node.fy = node.y
        pinnedByUser.current.add(node.id)
      }}
      onBackgroundClick={() => {
        onSelect(null)
      }}
      onZoom={onViewChange}
      onEngineStop={() => {
        if (!fitted.current) {
          fitted.current = true
          if (graphRef.current) fitView(graphRef.current)
        }
        onViewChange()
      }}
    />
  )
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

/** Physics off pins every node where it is; on again releases all but the user's pins. */
function useFreeze(
  nodes: ForceNode[],
  physics: boolean,
  pinnedByUser: RefObject<Set<string>>,
  graphRef: RefObject<GraphHandle | undefined>,
) {
  useEffect(() => {
    freezeLayout(nodes, !physics, pinnedByUser.current)
    if (physics) graphRef.current?.d3ReheatSimulation()
  }, [nodes, physics, pinnedByUser, graphRef])
}
