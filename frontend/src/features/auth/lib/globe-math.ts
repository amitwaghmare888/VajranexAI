/**
 * Geometry for the sign-in graph globe: points on a unit sphere, nearest-neighbour edges,
 * rotation, perspective projection and frame-rate independent easing. Pure functions only.
 */

export interface Vec3 {
  x: number
  y: number
  z: number
}

export interface Projected {
  /** Screen position in CSS pixels. */
  x: number
  y: number
  /** 0 (far side of the sphere) to 1 (nearest point to the viewer). */
  depth: number
  /** Perspective scale factor; greater than 1 for points nearer than the sphere centre. */
  scale: number
}

export interface Camera {
  /** Screen position of the sphere centre (CSS pixels). */
  cx: number
  cy: number
  /** On-screen radius of the sphere at its centre depth (CSS pixels). */
  radius: number
  /** Camera distance from the sphere centre, in sphere radii (> 1). Larger = flatter. */
  distance: number
}

const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5))

/**
 * `count` points spread evenly over the unit sphere (Fibonacci lattice). Deterministic, so the
 * globe looks the same on every visit.
 */
export function fibonacciSphere(count: number): Vec3[] {
  const points: Vec3[] = []
  for (let i = 0; i < count; i += 1) {
    const y = count === 1 ? 0 : 1 - (2 * i) / (count - 1)
    const ring = Math.sqrt(Math.max(0, 1 - y * y))
    const theta = GOLDEN_ANGLE * i
    points.push({ x: Math.cos(theta) * ring, y, z: Math.sin(theta) * ring })
  }
  return points
}

function distanceSquared(a: Vec3, b: Vec3): number {
  const dx = a.x - b.x
  const dy = a.y - b.y
  const dz = a.z - b.z
  return dx * dx + dy * dy + dz * dz
}

/**
 * Join every point to its `k` nearest neighbours.
 * @returns Unique undirected edges as index pairs `[i, j]` with `i < j`.
 */
export function nearestNeighbourEdges(points: readonly Vec3[], k: number): [number, number][] {
  const seen = new Set<string>()
  const edges: [number, number][] = []
  points.forEach((point, i) => {
    const nearest = points
      .map((other, j) => ({ j, d: distanceSquared(point, other) }))
      .filter(({ j }) => j !== i)
      .sort((a, b) => a.d - b.d)
      .slice(0, k)
    for (const { j } of nearest) {
      const a = Math.min(i, j)
      const b = Math.max(i, j)
      const key = `${String(a)}-${String(b)}`
      if (!seen.has(key)) {
        seen.add(key)
        edges.push([a, b])
      }
    }
  })
  return edges
}

/** Rotate by `yaw` around the vertical axis, then by `pitch` around the horizontal axis. */
export function rotate(point: Vec3, yaw: number, pitch: number): Vec3 {
  const cosY = Math.cos(yaw)
  const sinY = Math.sin(yaw)
  const x1 = point.x * cosY + point.z * sinY
  const z1 = -point.x * sinY + point.z * cosY
  const cosP = Math.cos(pitch)
  const sinP = Math.sin(pitch)
  return { x: x1, y: point.y * cosP - z1 * sinP, z: point.y * sinP + z1 * cosP }
}

/**
 * Perspective projection of a point on (or in) the unit sphere. The viewer looks along -z from
 * `camera.distance` radii away, so positive z is nearer.
 */
export function project(point: Vec3, camera: Camera): Projected {
  // 1 at the sphere's centre plane, larger when nearer, smaller when farther.
  const factor = camera.distance / Math.max(camera.distance - point.z, 1e-6)
  return {
    x: camera.cx + point.x * camera.radius * factor,
    y: camera.cy - point.y * camera.radius * factor,
    depth: Math.min(1, Math.max(0, (point.z + 1) / 2)),
    scale: factor,
  }
}

/**
 * Move `current` toward `target` by `perFrame` of the gap each 60 fps frame (0.06 = gentle),
 * compounded for `frames` so a 120 Hz display eases at the same speed as a 60 Hz one.
 */
export function frameLerp(current: number, target: number, perFrame: number, frames: number) {
  return target + (current - target) * (1 - perFrame) ** frames
}

/** Angular velocity after `frames` of friction (0.95 keeps 95 percent per frame). */
export function decayVelocity(velocity: number, friction: number, frames: number): number {
  return velocity * friction ** frames
}

/**
 * Parallax tilt toward the pointer. `offset` is the pointer position across the panel from
 * -1 to 1 (clamped); the result is in radians, at most `maxTilt` either way.
 */
export function parallaxTilt(offset: number, maxTilt: number): number {
  return Math.max(-1, Math.min(1, offset)) * maxTilt
}

/**
 * Glow for a node `distance` CSS pixels from the pointer: 1 on the pointer, easing smoothly
 * (smoothstep) to 0 at `radius` and beyond.
 */
export function proximityFalloff(distance: number, radius: number): number {
  const t = Math.max(0, Math.min(1, 1 - distance / radius))
  return t * t * (3 - 2 * t)
}

/**
 * A connected path of up to `length` nodes for the evidence trail: starts at `start` and
 * walks the graph, preferring unvisited neighbours that `usable` accepts (the visible front
 * of the globe). Deterministic for the same inputs.
 */
export function trailPath(
  neighbours: readonly (readonly number[])[],
  start: number,
  length: number,
  usable: (node: number) => boolean,
): number[] {
  const path = [start]
  while (path.length < length) {
    const last = path[path.length - 1] ?? start
    const next = (neighbours[last] ?? []).find((n) => usable(n) && !path.includes(n))
    if (next === undefined) break
    path.push(next)
  }
  return path
}

/**
 * Brightness (0 to 1) of trail node `index` at `elapsedMs` into the trail: each node lights
 * `staggerMs` after the previous one (in step with the trace rows), holds, then every node
 * fades out together between `holdMs` and `holdMs + fadeMs`.
 */
export function trailLight(
  elapsedMs: number,
  index: number,
  timing: { staggerMs: number; riseMs: number; holdMs: number; fadeMs: number },
): number {
  const rise = Math.max(0, Math.min(1, (elapsedMs - index * timing.staggerMs) / timing.riseMs))
  const fade = Math.max(0, Math.min(1, 1 - (elapsedMs - timing.holdMs) / timing.fadeMs))
  return Math.min(rise, fade)
}

/** Neighbour lists per node from undirected edges. */
export function adjacency(count: number, edges: readonly [number, number][]): number[][] {
  const lists: number[][] = Array.from({ length: count }, () => [])
  for (const [a, b] of edges) {
    lists[a]?.push(b)
    lists[b]?.push(a)
  }
  return lists
}
