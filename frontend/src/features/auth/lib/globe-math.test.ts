import { describe, expect, it } from 'vitest'

import {
  easeToward,
  fibonacciSphere,
  nearestNeighbourEdges,
  project,
  rotate,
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

describe('easeToward', () => {
  it('converges without overshooting and is frame-rate independent', () => {
    const oneStep = easeToward(0, 1, 4, 0.1)
    const twoHalfSteps = easeToward(easeToward(0, 1, 4, 0.05), 1, 4, 0.05)

    expect(oneStep).toBeGreaterThan(0)
    expect(oneStep).toBeLessThan(1)
    expect(twoHalfSteps).toBeCloseTo(oneStep)
  })
})
