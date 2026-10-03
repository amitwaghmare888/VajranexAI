import type { CollideForce, ManyBodyForce, PositionForce } from 'd3-force-3d'
import { describe, expect, it } from 'vitest'

import {
  configureForces,
  createMotion,
  type ElasticLinkForce,
  isMoving,
  elasticLink,
  linkDistance,
  linkShares,
  PHYSICS,
} from './forces'
import type { ForceLink, ForceNode } from './graph-model'

function node(id: string, x: number, y = 0): ForceNode {
  return {
    id,
    key: id,
    type: id.split(':')[0] ?? 'Phone',
    label: id,
    value: id,
    degree: 1,
    risk: null,
    case_count: 1,
    cross_case: false,
    threat_intel: [],
    case_id: null,
    watchlist: null,
    radius: 5,
    x,
    y,
    vx: 0,
    vy: 0,
  }
}

function link(source: string, target: string, type = 'MENTIONS'): ForceLink {
  return { id: `${source}|${target}`, source, target, type, artifactId: null, caseIds: [] }
}

describe('configureForces', () => {
  it('applies the documented PHYSICS constants and drops the centre force', () => {
    const forces = new Map<string, unknown>()
    const links = [link('Evidence:e', 'Phone:p')]
    const graph = {
      d3Force(name: string, force?: unknown) {
        if (force === undefined) return name === 'link' ? { links: () => links } : undefined
        forces.set(name, force)
        return graph
      },
    }
    configureForces(graph, createMotion())
    const hub = node('Evidence:e', 0)

    const charge = forces.get('charge') as ManyBodyForce<ForceNode>
    expect(charge.strength()(hub)).toBe(PHYSICS.charge)
    expect(charge.distanceMax()).toBe(PHYSICS.chargeDistanceMax)
    expect((forces.get('collide') as CollideForce<ForceNode>).radius()(hub)).toBe(
      hub.radius + PHYSICS.collidePadding,
    )
    for (const axis of ['x', 'y'])
      expect((forces.get(axis) as PositionForce<ForceNode>).strength()(hub)).toBe(PHYSICS.centering)
    expect(forces.get('center')).toBeNull()

    // The new link force took over force-graph's links and resolves their ends.
    ;(forces.get('link') as ElasticLinkForce).initialize([hub, node('Phone:p', 100)])
    expect(links[0]?.source).toBe(hub)
  })

  it('skips collision and coarsens charge for dense graphs, keeping the links', () => {
    const forces = new Map<string, unknown>()
    const links = [link('Evidence:e', 'Phone:p')]
    const graph = {
      d3Force(name: string, force?: unknown) {
        if (force !== undefined) forces.set(name, force)
        return force === undefined ? (forces.get(name) ?? { links: () => links }) : graph
      },
    }
    const motion = createMotion()
    configureForces(graph, motion)
    configureForces(graph, motion, true)
    expect(motion.decay).toBe(PHYSICS.denseAlphaDecay)
    expect(forces.get('collide')).toBeNull()
    expect((forces.get('charge') as ManyBodyForce<ForceNode>).theta()).toBe(PHYSICS.denseTheta)
    expect((forces.get('link') as ElasticLinkForce).links()).toBe(links)
  })

  it('sets link rest length by relation plus both radii', () => {
    const a = node('Evidence:e', 0)
    const b = node('Phone:p', 0)
    expect(linkDistance('MENTIONS', a, b)).toBe(45 + 10)
    expect(linkDistance('PART_OF', a, b)).toBe(70 + 10)
    expect(linkDistance('SENT_TO', a, b)).toBe(PHYSICS.defaultLinkDistance + 10)
  })
})

describe('elastic links', () => {
  it('splits a link evenly between leaves and caps a hub without letting it go', () => {
    expect(linkShares(1, 1)).toEqual([0.5, 0.5])
    const [leaf, hub] = linkShares(1, 10)
    expect(leaf + hub).toBeCloseTo(1)
    expect(hub).toBeGreaterThan(1 / 11) // d3's degree bias for this link
    for (const degree of [3, 10, 100]) {
      const [, share] = linkShares(1, degree)
      expect(degree * PHYSICS.linkStrength * share).toBeLessThanOrEqual(PHYSICS.maxLinkLoad)
    }
  })

  it('lets a dragged leaf pull its hub harder than d3 does', () => {
    const hub = node('Evidence:e', 0)
    const dragged = node('Phone:p', 300)
    const rest = linkDistance('MENTIONS', hub, dragged)
    const others = [node('Domain:a', 0, rest), node('Domain:b', 0, -rest), node('Url:c', -rest)]
    const force = elasticLink().links([dragged, ...others].map((n) => link(hub.id, n.id)))
    force.initialize([hub, dragged, ...others])

    force(0.3)
    const d3 = (300 - rest) * 0.3 * (1 / 5) // strength 1 / min degree, bias 1 / (1 + 4) to the hub
    expect(hub.vx).toBeGreaterThan(d3)
    expect(dragged.vx).toBeLessThan(0) // pulled back toward the hub
  })
})

/** A fake force-graph handle that records forces in the order d3 would run them. */
function recorder() {
  const forces = new Map<string, unknown>()
  const graph = {
    d3Force(name: string, force?: unknown) {
      if (force === undefined) return forces.get(name)
      forces.delete(name) // d3 drops a force set to null; a new one is added last
      if (force !== null) forces.set(name, force)
      return graph
    },
  }
  return { forces, graph }
}

type Tick = (alpha: number) => void

describe('motion', () => {
  it('drives the forces with its own energy, not the simulation alpha', () => {
    const { forces, graph } = recorder()
    const motion = createMotion()
    configureForces(graph, motion)
    const nodes = [node('Evidence:e', 0), node('Phone:p', 30)]
    const charge = forces.get('charge') as Tick & { initialize: (n: ForceNode[]) => void }
    charge.initialize(nodes)
    motion.energy = 0
    charge(1) // force-graph reheats d3 to alpha 1; the energy decides
    expect(nodes[0]?.vx).toBe(0)
    motion.energy = 1
    charge(1)
    expect(nodes[0]?.vx).toBeLessThan(0) // pushed away from the phone
  })

  it('cools after every other force, toward the drag, ambient or rest target', () => {
    const { forces, graph } = recorder()
    const motion = createMotion()
    configureForces(graph, motion)
    expect([...forces.keys()].at(-1)).toBe('cooling')
    const cool = forces.get('cooling') as Tick

    cool(1)
    expect(motion.energy).toBeCloseTo(1 - PHYSICS.alphaDecay)
    motion.energy = 0
    motion.dragging = true
    cool(1)
    expect(motion.energy).toBeCloseTo(PHYSICS.dragEnergy * PHYSICS.alphaDecay)
    motion.dragging = false
    motion.ambient = true
    expect(isMoving(motion)).toBe(true)
    motion.ambient = false
    motion.energy = PHYSICS.restEnergy / 2
    expect(isMoving(motion)).toBe(false)
  })

  it('wanders free nodes gently around their rest only while the layout is cool and pointed at', () => {
    const { forces, graph } = recorder()
    const motion = createMotion()
    configureForces(graph, motion)
    const nodes = [node('Evidence:e', 0), node('Phone:p', 30), node('Domain:d', 60)]
    const rest = nodes.map((n) => ({ x: n.x ?? 0, y: n.y ?? 0 }))
    const wander = forces.get('ambient') as Tick & { initialize: (n: ForceNode[]) => void }
    const cool = forces.get('cooling') as Tick
    wander.initialize(nodes)

    /** Ticks with only the wander and cooling (d3's velocity decay and integration). */
    const run = (ticks: number) => {
      let fastest = 0
      let farthest = 0
      for (let t = 0; t < ticks; t++) {
        wander(0)
        cool(0)
        for (const [i, n] of nodes.entries()) {
          n.vx = (n.vx ?? 0) * (1 - PHYSICS.velocityDecay)
          n.vy = (n.vy ?? 0) * (1 - PHYSICS.velocityDecay)
          n.x = (n.x ?? 0) + n.vx
          n.y = (n.y ?? 0) + n.vy
          fastest = Math.max(fastest, Math.hypot(n.vx, n.vy))
          const from = rest[i] ?? { x: 0, y: 0 }
          farthest = Math.max(farthest, Math.hypot(n.x - from.x, n.y - from.y))
        }
      }
      return { fastest, farthest }
    }
    motion.energy = PHYSICS.ambientEnergy
    expect(run(100).fastest).toBe(0) // pointer away
    motion.ambient = true
    const { fastest, farthest } = run(3 * PHYSICS.ambientPeriodTicks)
    expect(farthest).toBeGreaterThan(PHYSICS.ambientAmplitude / 2) // it does move
    expect(farthest).toBeLessThanOrEqual(PHYSICS.ambientAmplitude + 0.5) // and stays near rest
    expect(fastest).toBeLessThan(0.1) // graph units per tick: well under 1 px per frame

    motion.dragging = true // a drag heats the layout: the wander lets go of the nodes
    for (const n of nodes) Object.assign(n, { vx: 0, vy: 0 })
    motion.energy = PHYSICS.dragEnergy
    wander(0)
    expect(nodes.every((n) => n.vx === 0 && n.vy === 0)).toBe(true)
  })
})
