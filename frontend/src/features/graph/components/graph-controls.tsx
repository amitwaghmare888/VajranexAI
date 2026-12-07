import { Maximize, Minus, Pin, Plus } from 'lucide-react'
import { type ReactNode, type RefObject, useEffect, useRef } from 'react'

import { Button } from '@/shared/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import type { ForceNode } from '../lib/graph-model'
import { fitView } from '../lib/layout'
import { type GraphPalette, nodeSeverityColor } from '../lib/palette'
import type { GraphHandle } from './force-graph-view'

const MAP_WIDTH = 160
const MAP_HEIGHT = 100
const ZOOM_STEP = 1.5

interface ControlsProps {
  graphRef: RefObject<GraphHandle | undefined>
  nodes: readonly ForceNode[]
  palette: GraphPalette
  /** Canvas size, for the mini-map's viewport rectangle. */
  view: { width: number; height: number }
  /** Changes whenever the view moved; the mini-map redraws then. */
  version: number
  reducedMotion: boolean
  /** Small canvases leave out the mini-map (the legend needs the room). */
  showMiniMap: boolean
}

/** Zoom in, zoom out, fit to view and the mini-map (bottom right of the canvas). */
export function GraphControls({
  graphRef,
  nodes,
  palette,
  view,
  version,
  reducedMotion,
  showMiniMap,
}: ControlsProps) {
  const duration = reducedMotion ? 0 : 250
  const zoomBy = (factor: number) => {
    const graph = graphRef.current
    if (graph) graph.zoom(graph.zoom() * factor, duration)
  }
  return (
    <div className="flex items-end gap-2">
      <div className="pointer-events-auto flex flex-col overflow-hidden rounded-lg border border-border material-popover">
        <IconButton
          label="Zoom in"
          onClick={() => {
            zoomBy(ZOOM_STEP)
          }}
        >
          <Plus aria-hidden />
        </IconButton>
        <IconButton
          label="Zoom out"
          onClick={() => {
            zoomBy(1 / ZOOM_STEP)
          }}
        >
          <Minus aria-hidden />
        </IconButton>
        <IconButton
          label="Fit to view"
          onClick={() => {
            if (graphRef.current) fitView(graphRef.current)
          }}
        >
          <Maximize aria-hidden />
        </IconButton>
      </div>
      {showMiniMap && (
        <MiniMap
          graphRef={graphRef}
          nodes={nodes}
          palette={palette}
          view={view}
          version={version}
        />
      )}
    </div>
  )
}

function IconButton({
  label,
  onClick,
  children,
}: {
  label: string
  onClick: () => void
  children: ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={label}
          onClick={onClick}
          className="rounded-none"
        >
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="left">{label}</TooltipContent>
    </Tooltip>
  )
}

interface Frame {
  minX: number
  minY: number
  scale: number
}

/** The whole graph in miniature with the visible area outlined; click to centre there. */
function MiniMap({
  graphRef,
  nodes,
  palette,
  view,
  version,
}: Omit<ControlsProps, 'reducedMotion' | 'showMiniMap'>) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const frame = useRef<Frame>({ minX: 0, minY: 0, scale: 1 })

  useEffect(() => {
    const ctx = canvasRef.current?.getContext('2d')
    if (!ctx) return
    const xs = nodes.map((n) => n.x ?? 0)
    const ys = nodes.map((n) => n.y ?? 0)
    const minX = Math.min(...xs, 0)
    const minY = Math.min(...ys, 0)
    const spanX = Math.max(...xs, 1) - minX || 1
    const spanY = Math.max(...ys, 1) - minY || 1
    const scale = Math.min((MAP_WIDTH - 12) / spanX, (MAP_HEIGHT - 12) / spanY)
    frame.current = { minX: minX - 6 / scale, minY: minY - 6 / scale, scale }
    const toMap = (x: number, y: number) => [
      (x - frame.current.minX) * scale,
      (y - frame.current.minY) * scale,
    ]
    ctx.clearRect(0, 0, MAP_WIDTH, MAP_HEIGHT)
    for (const node of nodes) {
      const [x = 0, y = 0] = toMap(node.x ?? 0, node.y ?? 0)
      ctx.fillStyle = nodeSeverityColor(node, palette) ?? palette.entity[node.type] ?? palette.muted
      ctx.fillRect(x - 1, y - 1, 2, 2)
    }
    const graph = graphRef.current
    if (graph && view.width > 0) {
      const topLeft = graph.screen2GraphCoords(0, 0)
      const bottomRight = graph.screen2GraphCoords(view.width, view.height)
      const [x0 = 0, y0 = 0] = toMap(topLeft.x, topLeft.y)
      const [x1 = 0, y1 = 0] = toMap(bottomRight.x, bottomRight.y)
      ctx.strokeStyle = palette.accent
      ctx.lineWidth = 1
      ctx.strokeRect(x0, y0, x1 - x0, y1 - y0)
    }
  }, [graphRef, nodes, palette, view, version])

  return (
    <canvas
      ref={canvasRef}
      width={MAP_WIDTH}
      height={MAP_HEIGHT}
      role="img"
      aria-label="Mini-map: click to move the view there"
      className="pointer-events-auto cursor-pointer rounded-lg border border-border material-popover"
      onClick={(event) => {
        const box = event.currentTarget.getBoundingClientRect()
        const { minX, minY, scale } = frame.current
        const x = (event.clientX - box.left) / scale + minX
        const y = (event.clientY - box.top) / scale + minY
        graphRef.current?.centerAt(x, y, 300)
      }}
    />
  )
}

/** Void-Emerald signal and severity legend (bottom left). */
export function GraphLegend({
  types = [],
  palette,
  pinned = false,
}: {
  types?: readonly string[]
  palette: GraphPalette
  pinned?: boolean
}) {
  return (
    <div className="flex max-w-xl flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-border material-popover px-3 py-2 font-mono text-[11px] text-muted-foreground">
      {types.slice(0, 5).map((type) => (
        <span key={type} className="flex items-center gap-1.5">
          <span
            aria-hidden
            className="size-2 rounded-full"
            style={{ background: palette.entity[type] ?? palette.muted }}
          />
          {type === 'Account' ? 'UPI' : type}
        </span>
      ))}
      <span className="flex items-center gap-1.5">
        <span aria-hidden className="size-2 rounded-full bg-severity-critical" />
        Critical
      </span>
      <span className="flex items-center gap-1.5">
        <span aria-hidden className="size-2 rounded-full bg-severity-medium" />
        Suspicious
      </span>
      <span className="flex items-center gap-1.5">
        <span
          aria-hidden
          className="size-2.5 rounded-full border border-dashed border-muted-foreground"
        />
        Linked Cases
      </span>
      <span className="flex items-center gap-1.5">
        <span aria-hidden className="size-2.5 rounded-full border border-primary" />
        Watchlist
      </span>
      {pinned && (
        <span className="flex items-center gap-1.5">
          <Pin aria-hidden className="size-3 text-primary" />
          Pinned
        </span>
      )}
    </div>
  )
}
