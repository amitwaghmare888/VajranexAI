import {
  fibonacciSphere,
  nearestNeighbourEdges,
  project,
  rotate,
  type Projected,
  type Vec3,
} from './globe-math'

const POINT_COUNT = 120
const NEIGHBOURS = 3
const CAMERA_DISTANCE = 3.2
/** Sphere centre as a fraction of the canvas size: toward the divider on the right. */
const CENTRE_X = 0.8
const CENTRE_Y = 0.5
const RADIUS_OF_HEIGHT = 0.4
const RADIUS_OF_WIDTH = 0.52

const INDIGO = [99, 102, 241] as const
const CYAN = [125, 211, 252] as const
/** Share of points drawn in soft cyan; the rest are indigo. */
const CYAN_SHARE = 0.28
/** Clear zone around the headline: solid padding, then a soft edge (CSS pixels). */
const CLEAR_PADDING = 24
const CLEAR_BLUR = 40
const SHADOW_OFFSET = 100_000

export interface GlobeScene {
  points: Vec3[]
  edges: [number, number][]
  /** Per point: 0 = indigo, 1 = soft cyan. */
  tints: number[]
}

/** Area the globe must keep clear (the headline), in CSS pixels relative to the canvas. */
export interface ClearZone {
  x: number
  y: number
  width: number
  height: number
}

export interface FrameParams {
  width: number
  height: number
  dpr: number
  yaw: number
  pitch: number
  clearZone?: ClearZone | undefined
}

/** Build the static graph once: 120 points on a sphere, each joined to 3 nearest neighbours. */
export function createScene(): GlobeScene {
  const points = fibonacciSphere(POINT_COUNT)
  // Deterministic scatter of cyan points (golden-ratio sequence), so the look never changes.
  const tints = points.map((_, i) => ((i * 0.618_034) % 1 < CYAN_SHARE ? 1 : 0))
  return { points, edges: nearestNeighbourEdges(points, NEIGHBOURS), tints }
}

function rgba([r, g, b]: readonly number[], alpha: number): string {
  return `rgba(${String(r)}, ${String(g)}, ${String(b)}, ${alpha.toFixed(3)})`
}

/** Draw one frame. The canvas backing store is already sized to `width * dpr`. */
export function drawGlobe(ctx: CanvasRenderingContext2D, scene: GlobeScene, frame: FrameParams) {
  const { width, height, dpr } = frame
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, width, height)

  const camera = {
    cx: width * CENTRE_X,
    cy: height * CENTRE_Y,
    radius: Math.min(height * RADIUS_OF_HEIGHT, width * RADIUS_OF_WIDTH),
    distance: CAMERA_DISTANCE,
  }
  const projected: Projected[] = scene.points.map((p) =>
    project(rotate(p, frame.yaw, frame.pitch), camera),
  )

  ctx.lineCap = 'round'
  for (const [a, b] of scene.edges) {
    const pa = projected[a]
    const pb = projected[b]
    if (!pa || !pb) continue
    const depth = (pa.depth + pb.depth) / 2
    ctx.strokeStyle = rgba(INDIGO, 0.12 + 0.5 * depth ** 1.3)
    ctx.lineWidth = 0.6 + 0.7 * depth
    ctx.beginPath()
    ctx.moveTo(pa.x, pa.y)
    ctx.lineTo(pb.x, pb.y)
    ctx.stroke()
  }

  const order = projected
    .map((_, i) => i)
    .sort((i, j) => (projected[i]?.depth ?? 0) - (projected[j]?.depth ?? 0))
  for (const i of order) {
    const p = projected[i]
    if (!p) continue
    const colour = scene.tints[i] === 1 ? CYAN : INDIGO
    const radius = (1 + 2 * p.depth) * p.scale
    if (p.depth > 0.6) {
      ctx.fillStyle = rgba(colour, 0.16 * p.depth)
      ctx.beginPath()
      ctx.arc(p.x, p.y, radius * 3, 0, Math.PI * 2)
      ctx.fill()
    }
    ctx.fillStyle = rgba(colour, 0.4 + 0.6 * p.depth)
    ctx.beginPath()
    ctx.arc(p.x, p.y, radius, 0, Math.PI * 2)
    ctx.fill()
  }

  if (frame.clearZone) clearAround(ctx, frame.clearZone, dpr)
}

/**
 * Erase a soft-edged rectangle around the headline so no line or point ever crosses the text.
 * The rectangle is drawn far off-canvas and only its blurred shadow lands on the zone, which
 * gives a soft edge on every side. Shadow blur and offset are in device pixels (not scaled by
 * the transform), hence the `dpr` factors.
 */
function clearAround(ctx: CanvasRenderingContext2D, zone: ClearZone, dpr: number) {
  ctx.save()
  ctx.globalCompositeOperation = 'destination-out'
  ctx.shadowColor = 'rgba(0, 0, 0, 1)'
  ctx.shadowBlur = CLEAR_BLUR * dpr
  ctx.shadowOffsetX = SHADOW_OFFSET * dpr
  ctx.fillStyle = 'rgba(0, 0, 0, 1)'
  ctx.fillRect(
    zone.x - CLEAR_PADDING - SHADOW_OFFSET,
    zone.y - CLEAR_PADDING,
    zone.width + CLEAR_PADDING * 2,
    zone.height + CLEAR_PADDING * 2,
  )
  ctx.restore()
}
