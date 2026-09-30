import {
  adjacency,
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
/** Share of points drawn in the secondary tint; the rest use the node colour. */
const ALT_SHARE = 0.28

type Rgb = readonly [number, number, number]

/** Globe colours, read from the `--globe-*` tokens so both themes stay legible. */
export interface GlobePalette {
  node: Rgb
  alt: Rgb
  /** Trail and proximity highlight (the accent). */
  accent: Rgb
  /** Multiplies every alpha: light backgrounds need less halo and more line. */
  haloStrength: number
}

export interface GlobeScene {
  points: Vec3[]
  edges: [number, number][]
  neighbours: number[][]
  /** Per point: 0 = node colour, 1 = secondary tint. */
  tints: number[]
}

/** The travelling pulse: `at` is a fractional index along `path` (1.5 = halfway 1 to 2). */
export interface Pulse {
  path: readonly number[]
  at: number
  strength: number
}

export interface FrameParams {
  width: number
  height: number
  dpr: number
  yaw: number
  pitch: number
  palette: GlobePalette
  /** Per node highlight from 0 to 1 (pointer proximity and the evidence trail). */
  lit: Float32Array
  pulse?: Pulse | undefined
}

/** Build the static graph once: 120 points on a sphere, each joined to 3 nearest neighbours. */
export function createScene(): GlobeScene {
  const points = fibonacciSphere(POINT_COUNT)
  const edges = nearestNeighbourEdges(points, NEIGHBOURS)
  // Deterministic scatter of tinted points (golden-ratio sequence), so the look never changes.
  const tints = points.map((_, i) => ((i * 0.618_034) % 1 < ALT_SHARE ? 1 : 0))
  return { points, edges, neighbours: adjacency(points.length, edges), tints }
}

/** Parse a `#rgb` or `#rrggbb` token value; anything else falls back to `fallback`. */
export function parseHex(value: string, fallback: Rgb): Rgb {
  const hex = value.trim().replace(/^#/, '')
  const full = hex.length === 3 ? hex.replace(/./g, (c) => c + c) : hex
  if (!/^[0-9a-f]{6}$/i.test(full)) return fallback
  const n = Number.parseInt(full, 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function mix(a: Rgb, b: Rgb, t: number): Rgb {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]
}

function rgba([r, g, b]: Rgb, alpha: number): string {
  const a = Math.max(0, Math.min(1, alpha))
  return `rgba(${String(Math.round(r))}, ${String(Math.round(g))}, ${String(Math.round(b))}, ${a.toFixed(3)})`
}

function dot(ctx: CanvasRenderingContext2D, x: number, y: number, radius: number) {
  ctx.beginPath()
  ctx.arc(x, y, radius, 0, Math.PI * 2)
  ctx.fill()
}

/**
 * Draw one frame. The canvas backing store is already sized to `width * dpr`.
 * @returns Screen positions of every node, used for pointer proximity and the trail.
 */
export function drawGlobe(
  ctx: CanvasRenderingContext2D,
  scene: GlobeScene,
  frame: FrameParams,
): Projected[] {
  const { width, height, dpr, palette, lit } = frame
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, width, height)

  const camera = {
    cx: width * CENTRE_X,
    cy: height * CENTRE_Y,
    radius: Math.min(height * RADIUS_OF_HEIGHT, width * RADIUS_OF_WIDTH),
    distance: CAMERA_DISTANCE,
  }
  const projected = scene.points.map((p) => project(rotate(p, frame.yaw, frame.pitch), camera))
  // Highlights fade on the far side so the back of the globe never outshines the front.
  const glow = (i: number) => (lit[i] ?? 0) * (0.35 + 0.65 * (projected[i]?.depth ?? 0))

  ctx.lineCap = 'round'
  for (const [a, b] of scene.edges) {
    const pa = projected[a]
    const pb = projected[b]
    if (!pa || !pb) continue
    const depth = (pa.depth + pb.depth) / 2
    const shine = Math.min(glow(a), glow(b))
    ctx.strokeStyle = rgba(
      mix(palette.node, palette.accent, shine),
      0.08 + 0.34 * depth ** 1.3 + 0.55 * shine,
    )
    ctx.lineWidth = 0.6 + 0.6 * depth + 0.8 * shine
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
    const shine = glow(i)
    const colour = mix(scene.tints[i] === 1 ? palette.alt : palette.node, palette.accent, shine)
    const radius = (1 + 2 * p.depth) * p.scale * (1 + 0.7 * shine)
    const halo = Math.max(p.depth > 0.6 ? 0.12 * p.depth : 0, 0.3 * shine) * palette.haloStrength
    if (halo > 0.01) {
      ctx.fillStyle = rgba(colour, halo)
      dot(ctx, p.x, p.y, radius * 3.2)
    }
    ctx.fillStyle = rgba(colour, 0.3 + 0.5 * p.depth + 0.4 * shine)
    dot(ctx, p.x, p.y, radius)
  }

  if (frame.pulse) drawPulse(ctx, projected, frame.pulse, palette)
  return projected
}

/** A small accent dot travelling along the trail edges. */
function drawPulse(
  ctx: CanvasRenderingContext2D,
  projected: readonly Projected[],
  pulse: Pulse,
  palette: GlobePalette,
) {
  const step = Math.floor(pulse.at)
  const from = projected[pulse.path[step] ?? -1]
  const to = projected[pulse.path[step + 1] ?? -1] ?? from
  if (!from || !to || pulse.strength <= 0) return
  const t = pulse.at - step
  const x = from.x + (to.x - from.x) * t
  const y = from.y + (to.y - from.y) * t
  ctx.fillStyle = rgba(palette.accent, 0.35 * pulse.strength * palette.haloStrength)
  dot(ctx, x, y, 7)
  ctx.fillStyle = rgba(palette.accent, pulse.strength)
  dot(ctx, x, y, 2.4)
}
