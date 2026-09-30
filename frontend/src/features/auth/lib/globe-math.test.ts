import { describe, expect, it } from 'vitest'

import {
  adjacency,
  decayVelocity,
  frameLerp,
  fibonacciSphere,
  nearestNeighbourEdges,
  parallaxTilt,
  project,
  proximityFalloff,
  rotate,
  trailLight,
  trailPath,
  type Camera,
} from './globe-math'

const camera: Camera = { cx: 400, cy: 300, radius: 200, distance: 4 }

describe('project', () => {
  it('maps the sphere centre and the centre plane without distortion', () => {
    expect(project({ x: 0, y: 0, z: 0 }, camera)).toEqual({ x: 400, y: 300, depth: 0.5, scale: 1 })
    const rim = project({ x: 1, y: 0, z: 0 }, camera)
    expect(rim.x).toBeCloseTo(600)
    expect(rim.scale).toBeCloseTo(1)
  })

  it('draws nearer points larger and farther from the centre', () => {
    const near = project({ x: 0.5, y: 0.5, z: 0.7 }, camera)
    const far = project({ x: 0.5, y: 0.5, z: -0.7 }, camera)

    expect(near.scale).toBeGreaterThan(1)
    expect(far.scale).toBeLessThan(1)
    expect(near.depth).toBeGreaterThan(far.depth)
    expect(near.x - camera.cx).toBeGreaterThan(far.x - camera.cx)
  })

  it('puts positive y above the centre (screen y grows downward)', () => {
    expect(project({ x: 0, y: 1, z: 0 }, camera).y).toBeCloseTo(100)
  })

  it('matches the pinhole formula', () => {
    const p = { x: 0.3, y: -0.2, z: 0.5 }
    const factor = camera.distance / (camera.distance - p.z)
    const projected = project(p, camera)

    expect(projected.x).toBeCloseTo(camera.cx + p.x * camera.radius * factor)
    expect(projected.y).toBeCloseTo(camera.cy - p.y * camera.radius * factor)
    expect(projected.scale).toBeCloseTo(factor)
  })
})

describe('rotate', () => {
  it('turns +x toward -z for a quarter yaw and keeps length', () => {
    const turned = rotate({ x: 1, y: 0, z: 0 }, Math.PI / 2, 0)

    expect(turned.x).toBeCloseTo(0)
    expect(turned.z).toBeCloseTo(-1)
    expect(Math.hypot(turned.x, turned.y, turned.z)).toBeCloseTo(1)
  })

  it('tilts +y toward +z with positive pitch', () => {
    const tilted = rotate({ x: 0, y: 1, z: 0 }, 0, Math.PI / 2)

    expect(tilted.y).toBeCloseTo(0)
    expect(tilted.z).toBeCloseTo(1)
  })
})

describe('fibonacciSphere and nearestNeighbourEdges', () => {
  it('spreads unit-length points and joins them without duplicate edges', () => {
    const points = fibonacciSphere(120)
    const edges = nearestNeighbourEdges(points, 3)

    expect(points).toHaveLength(120)
    for (const p of points) expect(Math.hypot(p.x, p.y, p.z)).toBeCloseTo(1)
    expect(new Set(edges.map(([a, b]) => `${String(a)}-${String(b)}`)).size).toBe(edges.length)
    expect(edges.every(([a, b]) => a < b)).toBe(true)
    expect(edges.length).toBeGreaterThanOrEqual(180)
    expect(edges.length).toBeLessThanOrEqual(360)
  })
})

describe('frameLerp (parallax easing)', () => {
  it('covers 6 percent of the gap per frame and is frame-rate independent', () => {
    expect(frameLerp(0, 1, 0.06, 1)).toBeCloseTo(0.06)
    const twoHalfFrames = frameLerp(frameLerp(0, 1, 0.06, 0.5), 1, 0.06, 0.5)
    expect(twoHalfFrames).toBeCloseTo(frameLerp(0, 1, 0.06, 1))
  })

  it('converges on the target without overshooting', () => {
    const after = frameLerp(0, 1, 0.06, 120)
    expect(after).toBeGreaterThan(0.99)
    expect(after).toBeLessThanOrEqual(1)
  })
})

describe('parallaxTilt', () => {
  it('tilts at most maxTilt either way', () => {
    const max = (12 * Math.PI) / 180
    expect(parallaxTilt(0, max)).toBe(0)
    expect(parallaxTilt(0.5, max)).toBeCloseTo(max / 2)
    expect(parallaxTilt(3, max)).toBeCloseTo(max)
    expect(parallaxTilt(-3, max)).toBeCloseTo(-max)
  })
})

describe('decayVelocity (drag momentum)', () => {
  it('keeps 95 percent per frame and settles towards zero', () => {
    expect(decayVelocity(1, 0.95, 1)).toBeCloseTo(0.95)
    expect(decayVelocity(1, 0.95, 2)).toBeCloseTo(0.9025)
    expect(Math.abs(decayVelocity(-0.3, 0.95, 180))).toBeLessThan(0.001)
  })
})

describe('proximityFalloff', () => {
  it('is 1 on the pointer, 0 beyond the radius and falls off smoothly between', () => {
    expect(proximityFalloff(0, 120)).toBe(1)
    expect(proximityFalloff(120, 120)).toBe(0)
    expect(proximityFalloff(500, 120)).toBe(0)
    expect(proximityFalloff(60, 120)).toBeCloseTo(0.5)
    expect(proximityFalloff(30, 120)).toBeGreaterThan(proximityFalloff(90, 120))
  })
})

describe('trailPath', () => {
  const edges: [number, number][] = [
    [0, 1],
    [1, 2],
    [2, 3],
    [3, 4],
    [4, 5],
    [1, 6],
  ]
  const neighbours = adjacency(7, edges)

  it('walks connected, unvisited nodes up to the requested length', () => {
    const path = trailPath(neighbours, 0, 5, () => true)
    expect(path).toEqual([0, 1, 2, 3, 4])
    for (let i = 1; i < path.length; i += 1) {
      expect(neighbours[path[i - 1] ?? -1]).toContain(path[i])
    }
  })

  it('skips unusable nodes and stops early at a dead end', () => {
    expect(trailPath(neighbours, 0, 5, (n) => n !== 2)).toEqual([0, 1, 6])
  })
})

describe('trailLight', () => {
  const timing = { staggerMs: 120, riseMs: 200, holdMs: 2400, fadeMs: 800 }

  it('lights nodes one after another, holds, then fades them all out', () => {
    expect(trailLight(0, 0, timing)).toBe(0)
    expect(trailLight(200, 0, timing)).toBe(1)
    expect(trailLight(200, 2, timing)).toBe(0)
    expect(trailLight(440, 2, timing)).toBe(1)
    expect(trailLight(2800, 4, timing)).toBeCloseTo(0.5)
    expect(trailLight(3200, 0, timing)).toBe(0)
  })
})
