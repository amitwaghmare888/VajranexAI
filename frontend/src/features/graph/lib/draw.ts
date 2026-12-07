import type { ForceLink, ForceNode, Highlight } from './graph-model'
import { type GraphPalette, nodeSeverityColor } from './palette'

/** Above this many nodes, labels and rings wait for a closer zoom (level of detail). */
export const DENSE_NODES = 300
/** Up to this many nodes every label fits: they show at any zoom. */
export const SPARSE_NODES = 60
const LABEL_FADE_START = 1.2 // zoom where labels start to appear
const LABEL_FADE_END = 2 // zoom where they are fully visible
const DIMMED = 0.14

export interface DrawState {
  palette: GraphPalette
  lit: Highlight
  selected: string | null
  hovered: string | null
  showLabels: boolean
  dense: boolean
  sparse: boolean
  /** Keys on the watchlist (accent ring). */
  watchlisted: ReadonlySet<string>
  /** Keys the user pinned (pin marker). */
  pinned: ReadonlySet<string>
}

/** `#rrggbb` with an alpha, for canvas strokes; other colour forms are returned as they are. */
export function withAlpha(color: string, alpha: number): string {
  const match = /^#([0-9a-f]{6})$/i.exec(color)
  if (!match?.[1]) return color
  const value = parseInt(match[1], 16)
  return `rgba(${(value >> 16) & 255}, ${(value >> 8) & 255}, ${value & 255}, ${alpha})`
}

/** Label opacity at zoom `scale`: fades in between 1.2 and 2 (dense graphs from 2); sparse
 * graphs always show their labels. */
export function labelAlpha(scale: number, dense: boolean, sparse = false): number {
  if (sparse) return 1
  const start = dense ? LABEL_FADE_END : LABEL_FADE_START
  return Math.max(0, Math.min(1, (scale - start) / (LABEL_FADE_END - LABEL_FADE_START)))
}

function ring(
  ctx: CanvasRenderingContext2D,
  node: ForceNode,
  radius: number,
  color: string,
  width: number,
  dash: number[] = [],
) {
  ctx.beginPath()
  ctx.setLineDash(dash)
  ctx.arc(node.x ?? 0, node.y ?? 0, radius, 0, 2 * Math.PI)
  ctx.strokeStyle = color
  ctx.lineWidth = width
  ctx.stroke()
  ctx.setLineDash([])
}

/**
 * One node on the obsidian canvas: monochromatic geometry by default, with chromatic color
 * reserved strictly for risk severity (critical, high, medium).
 */
export function drawNode(
  node: ForceNode,
  ctx: CanvasRenderingContext2D,
  scale: number,
  state: DrawState,
) {
  const { palette, lit } = state
  const focused = node.id === state.selected || node.id === state.hovered
  const dim = lit.nodes.size > 0 && !lit.nodes.has(node.id)
  const px = 1 / scale // one screen pixel in graph units
  const x = node.x ?? 0
  const y = node.y ?? 0
  const severity = nodeSeverityColor(node, palette)
  const detailed = !state.dense || scale >= LABEL_FADE_END || focused

  ctx.globalAlpha = dim ? DIMMED : 1

  if (severity && detailed) {
    ctx.beginPath()
    ctx.arc(x, y, node.radius + 4 * px, 0, 2 * Math.PI)
    ctx.fillStyle = withAlpha(severity, 0.14)
    ctx.fill()
  }

  if (node.id === state.selected) {
    ctx.shadowColor = severity ?? palette.accent
    ctx.shadowBlur = 12
  }

  ctx.beginPath()
  ctx.arc(x, y, node.radius, 0, 2 * Math.PI)
  const entityTone = palette.entity[node.type] ?? palette.muted
  if (severity) {
    ctx.fillStyle = severity
    ctx.fill()
    ctx.strokeStyle = palette.canvas
    ctx.lineWidth = px
    ctx.stroke()
  } else if (node.type === 'Case') {
    ctx.fillStyle = palette.surface
    ctx.fill()
    ctx.strokeStyle = palette.accent
    ctx.lineWidth = 1.75 * px
    ctx.stroke()
    ctx.beginPath()
    ctx.arc(x, y, Math.max(1.5, node.radius * 0.34), 0, 2 * Math.PI)
    ctx.fillStyle = palette.accent
    ctx.fill()
  } else if (node.type === 'Evidence') {
    ctx.fillStyle = palette.low
    ctx.fill()
  } else {
    ctx.fillStyle = palette.surface
    ctx.fill()
    ctx.strokeStyle = entityTone
    ctx.lineWidth = 1.6 * px
    ctx.stroke()
    ctx.beginPath()
    ctx.arc(x, y, Math.max(1.2, node.radius * 0.28), 0, 2 * Math.PI)
    ctx.fillStyle = entityTone
    ctx.fill()
  }
  ctx.shadowBlur = 0

  if (detailed) {
    if (node.cross_case) ring(ctx, node, node.radius + 3 * px, palette.low, px, [3 * px, 2 * px])
    if (state.watchlisted.has(node.id)) {
      ring(ctx, node, node.radius + 5 * px, severity ?? palette.accent, 1.5 * px)
    }
    if (node.threat_intel.some((v) => v.verdict === 'malicious')) {
      ring(ctx, node, node.radius + 2.2 * px, palette.critical, 1.5 * px)
    }
  }

  if (node.id === state.selected) {
    ring(ctx, node, node.radius + 7 * px, severity ?? palette.accent, 2 * px)
  }
  if (state.pinned.has(node.id)) {
    const offset = (node.radius + 10 * px) * Math.SQRT1_2 // outside the rings, top right
    drawPin(ctx, x + offset, y - offset, px, palette)
  }

  const alpha = focused ? 1 : state.showLabels ? labelAlpha(scale, state.dense, state.sparse) : 0
  if (alpha > 0) {
    ctx.globalAlpha = (dim ? DIMMED : 1) * alpha
    const fontSize = 11 * px
    ctx.font = `${fontSize}px "JetBrains Mono Variable", ui-monospace, monospace`
    ctx.textBaseline = 'middle'
    const labelX = x + node.radius + 5 * px
    if (focused || scale >= 1.4) {
      const textW = ctx.measureText(node.label).width
      const padX = 5 * px
      const boxH = 16 * px
      ctx.fillStyle = withAlpha(palette.surface, 0.92)
      ctx.fillRect(labelX - padX / 2, y - boxH / 2, textW + padX, boxH)
      ctx.strokeStyle = focused ? (severity ?? palette.accent) : palette.border
      ctx.lineWidth = px
      ctx.strokeRect(labelX - padX / 2, y - boxH / 2, textW + padX, boxH)
    }
    ctx.fillStyle = focused ? palette.label : withAlpha(palette.label, 0.9)
    ctx.fillText(node.label, labelX, y)
  }
  ctx.globalAlpha = 1
}

/** A small push pin (head and needle pointing at the node): the user pinned it there. */
function drawPin(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  px: number,
  palette: GraphPalette,
) {
  ctx.beginPath()
  ctx.moveTo(x, y)
  ctx.lineTo(x - 4 * px, y + 4 * px)
  ctx.strokeStyle = palette.label
  ctx.lineWidth = 1.5 * px
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(x, y, 3.5 * px, 0, 2 * Math.PI)
  ctx.fillStyle = palette.accent
  ctx.fill()
  ctx.strokeStyle = palette.surface
  ctx.lineWidth = px
  ctx.stroke()
}

/** Link colour: emerald highlight for focused links, refined slate hairlines otherwise. */
export function linkColor(link: ForceLink, state: DrawState): string {
  if (state.lit.links.has(link.id)) return withAlpha(state.palette.accent, 0.9)
  return withAlpha(state.palette.edge, state.lit.nodes.size > 0 ? 0.08 : 0.32)
}

/** The relation name at the middle of a link, drawn only for the selected node's links. */
export function drawLinkLabel(
  link: ForceLink,
  ctx: CanvasRenderingContext2D,
  scale: number,
  state: DrawState,
) {
  const { source, target } = link
  if (typeof source === 'string' || typeof target === 'string') return
  if (state.selected === null || (source.id !== state.selected && target.id !== state.selected))
    return
  const px = 1 / scale
  const x = ((source.x ?? 0) + (target.x ?? 0)) / 2
  const y = ((source.y ?? 0) + (target.y ?? 0)) / 2
  ctx.font = `${10 * px}px "JetBrains Mono Variable", ui-monospace, monospace`
  const width = ctx.measureText(link.type).width + 8 * px
  ctx.fillStyle = state.palette.surface
  ctx.fillRect(x - width / 2, y - 7 * px, width, 14 * px)
  ctx.strokeStyle = state.palette.border
  ctx.lineWidth = px
  ctx.strokeRect(x - width / 2, y - 7 * px, width, 14 * px)
  ctx.fillStyle = state.palette.label
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(link.type, x, y)
  ctx.textAlign = 'start'
}
