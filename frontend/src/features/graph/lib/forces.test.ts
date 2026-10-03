import type { CollideForce, ManyBodyForce, PositionForce } from 'd3-force-3d'
import { describe, expect, it } from 'vitest'

import {
  configureForces,
  type ElasticLinkForce,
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
    configureForces(graph)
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
    configureForces(graph)
    configureForces(graph, true)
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
