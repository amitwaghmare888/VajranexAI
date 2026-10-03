import { forceCollide, forceManyBody, forceX, forceY } from 'd3-force-3d'

import type { ForceLink, ForceNode } from './graph-model'

/**
 * Physics of the force graph, aiming for the Obsidian feel: dragging any node pulls its
 * neighbours, the whole graph reacts elastically and settles again. Tuned by dragging leaves and
 * hubs on case graphs and on a generated 2,000-node graph (docs/SESSION_LOG_GRAPH_PHYSICS.md).
 */
export const PHYSICS = {
  /** Spring stiffness, the same for every link. d3's default is 1 / the smaller degree, with
   * each end moved in inverse proportion to its degree, so a leaf barely moves its hub. */
  linkStrength: 0.7,
  /** Most correction one node takes from all its links per tick at alpha 1. A node's share of
   * each link is capped by it, so a hub moves with its leaves but cannot overshoot. */
  maxLinkLoad: 2.5,
  /** Rest length by relation, in graph units; both node radii are added. */
  linkDistance: { MENTIONS: 45, PART_OF: 70 } as Readonly<Record<string, number>>,
  defaultLinkDistance: 55,
  /** Repulsion between nodes (negative) and the range beyond which it is ignored. */
  charge: -180,
  chargeDistanceMax: 400,
  /** Gap kept between node edges. */
  collidePadding: 4,
  /** Big graphs (above DENSE_NODES) skip the collision pass, since charge alone keeps nodes
   * apart at the zoom they are seen at, and charge uses a coarser Barnes-Hut approximation (d3's
   * default theta is 0.9). On 2,000 nodes this halves a tick, so dragging stays above 30 fps. */
  denseTheta: 1.5,
  /** Weak pull toward the origin on each axis that keeps the graph together. It replaces d3's
   * centre force, which shifts every node when one is dragged. */
  centering: 0.04,
  /** Share of velocity lost per tick: lower glides longer. Reduced motion damps harder so
   * neighbours follow a drag without bouncing. */
  velocityDecay: 0.3,
  reducedMotionVelocityDecay: 0.6,
  /** How fast the simulation cools after a change; big graphs cool faster. */
  alphaDecay: 0.015,
  denseAlphaDecay: 0.03,
  /** Ticks computed before the first frame: big graphs skip settling from scratch, reduced
   * motion computes the whole layout up front. */
  denseWarmupTicks: 80,
  reducedMotionWarmupTicks: 300,
  /** The simulation stops (and stops using CPU) this long after the last drag or change. */
  cooldownMs: 15_000,
  /** The first fit to view, once the layout has mostly settled (about 4 s at 60 fps). */
  fitAfterTicks: 240,
} as const

/** Rest length of a link: by relation, plus both node radii so big nodes keep their gap. */
export function linkDistance(type: string, source: ForceNode, target: ForceNode): number {
  return (PHYSICS.linkDistance[type] ?? PHYSICS.defaultLinkDistance) + source.radius + target.radius
}

/**
 * How a link's correction splits between its ends, from their degrees: half each, unless an end
 * has so many links that half of each would exceed `maxLinkLoad`. Returns [source, target].
 */
export function linkShares(sourceDegree: number, targetDegree: number): [number, number] {
  const cap = (degree: number) =>
    Math.min(1, PHYSICS.maxLinkLoad / (PHYSICS.linkStrength * Math.max(degree, 1)))
  const source = cap(sourceDegree)
  const target = cap(targetDegree)
  const total = Math.max(1, source + target)
  return [source / total, target / total]
}

/** The link force as force-graph drives it (`id`, `links`) plus d3's force protocol. */
export interface ElasticLinkForce {
  (alpha: number): void
  initialize: (nodes: ForceNode[]) => void
  id: (accessor: (node: ForceNode) => string) => ElasticLinkForce
  links: {
    (): ForceLink[]
    (links: ForceLink[]): ElasticLinkForce
  }
}

interface Spring {
  source: ForceNode
  target: ForceNode
  distance: number
  sourceShare: number
  targetShare: number
}

/**
 * A spring per link with a constant strength and degree-capped shares (see `linkShares`).
 * Like d3's link force it resolves `source` and `target` ids to the node objects.
 */
export function elasticLink(): ElasticLinkForce {
  let nodes: ForceNode[] = []
  let links: ForceLink[] = []
  let idOf = (node: ForceNode) => node.id
  let springs: Spring[] = []

  function resolve() {
    const byId = new Map(nodes.map((node) => [idOf(node), node]))
    const node = (end: string | ForceNode) => {
      if (typeof end !== 'string') return end
      const found = byId.get(end)
      if (!found) throw new Error(`node not found: ${end}`)
      return found
    }
    const degree = new Map<ForceNode, number>()
    for (const link of links) {
      link.source = node(link.source)
      link.target = node(link.target)
      degree.set(link.source, (degree.get(link.source) ?? 0) + 1)
      degree.set(link.target, (degree.get(link.target) ?? 0) + 1)
    }
    springs = links.map((link) => {
      const source = link.source as ForceNode
      const target = link.target as ForceNode
      const [sourceShare, targetShare] = linkShares(
        degree.get(source) ?? 1,
        degree.get(target) ?? 1,
      )
      const distance = linkDistance(link.type, source, target)
      return { source, target, distance, sourceShare, targetShare }
    })
  }

  const force = ((alpha: number) => {
    for (const { source, target, distance, sourceShare, targetShare } of springs) {
      let dx = (target.x ?? 0) + (target.vx ?? 0) - (source.x ?? 0) - (source.vx ?? 0)
      let dy = (target.y ?? 0) + (target.vy ?? 0) - (source.y ?? 0) - (source.vy ?? 0)
      const length = Math.hypot(dx, dy) || 1e-6
      const k = ((length - distance) / length) * alpha * PHYSICS.linkStrength
      dx *= k
      dy *= k
      target.vx = (target.vx ?? 0) - dx * targetShare
      target.vy = (target.vy ?? 0) - dy * targetShare
      source.vx = (source.vx ?? 0) + dx * sourceShare
      source.vy = (source.vy ?? 0) + dy * sourceShare
    }
  }) as ElasticLinkForce
  force.initialize = (next) => {
    nodes = next
    resolve()
  }
  force.id = (accessor) => {
    idOf = accessor
    return force
  }
  force.links = ((next?: ForceLink[]) => {
    if (next === undefined) return links
    links = next
    if (nodes.length) resolve()
    return force
  }) as ElasticLinkForce['links']
  return force
}

/** The part of force-graph's handle that sets forces. */
interface Simulation {
  d3Force(name: string, force?: unknown): unknown
}

/**
 * Replace force-graph's default forces with the `PHYSICS` ones: elastic links, charge with a
 * range, collision by node radius (not for `dense` graphs) and weak x/y centering instead of the
 * centre force. Safe to call again when `dense` changes: the links carry over.
 */
export function configureForces(graph: Simulation, dense = false): void {
  const previous = graph.d3Force('link') as { links?: () => ForceLink[] } | undefined
  graph.d3Force('link', elasticLink().links(previous?.links?.() ?? []))
  const charge = forceManyBody<ForceNode>()
    .strength(PHYSICS.charge)
    .distanceMax(PHYSICS.chargeDistanceMax)
  graph.d3Force('charge', dense ? charge.theta(PHYSICS.denseTheta) : charge)
  graph.d3Force(
    'collide',
    dense ? null : forceCollide<ForceNode>((node) => node.radius + PHYSICS.collidePadding),
  )
  graph.d3Force('center', null)
  graph.d3Force('x', forceX<ForceNode>(0).strength(PHYSICS.centering))
  graph.d3Force('y', forceY<ForceNode>(0).strength(PHYSICS.centering))
}
