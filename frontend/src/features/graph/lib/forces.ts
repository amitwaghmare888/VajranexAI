import { type Force, forceCollide, forceManyBody, forceX, forceY } from 'd3-force-3d'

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
  /** How fast the layout's energy (d3's alpha, see `Motion`) moves toward its target each tick;
   * big graphs cool faster. */
  alphaDecay: 0.015,
  denseAlphaDecay: 0.03,
  /** Ticks computed before the first frame, so the first fit to view is close to the settled
   * layout and never jumps later (energy 1 to about 0.3). Reduced motion computes the whole
   * layout up front. */
  warmupTicks: 80,
  reducedMotionWarmupTicks: 300,
  /** Energy while a node is dragged (d3 and force-graph use alphaTarget 0.3), also the reheat
   * when the graph's content changes or a node is unpinned. */
  dragEnergy: 0.3,
  /** Ambient life while the pointer is over the canvas (alphaTarget 0.01): once the layout has
   * cooled, every free node wanders around its resting place on its own slow loop, at most
   * `ambientAmplitude` graph units away, one loop per `ambientPeriodTicks` (8 s at 60 fps),
   * pulled along by a spring of `ambientPull`. The loop moves about 0.04 units per tick, well
   * under 1 px per frame at any usual zoom. A push alone would not do: at this energy the
   * other forces barely hold a leaf, and nodes slid tens of pixels. */
  ambientEnergy: 0.01,
  ambientAmplitude: 3,
  ambientPeriodTicks: 480,
  ambientPull: 0.02,
  /** The ambient drift stops this long after the pointer leaves the canvas. */
  ambientLingerMs: 10_000,
  /** Below this energy, with nothing holding it up, the layout is at rest and the engine
   * stops `stopDelayMs` later (redraws pause until the next change). d3's alphaMin: stopping
   * earlier leaves the layout short of its equilibrium, and the ambient drift would then
   * finish the settling as a visible slide. */
  restEnergy: 0.001,
  stopDelayMs: 300,
} as const

/**
 * The layout's energy: d3's alpha, kept here because force-graph exposes neither alpha nor
 * alphaTarget. The forces read `energy`; the `cooling` force moves it toward the target (drag,
 * ambient or rest) every tick. Mutated in place by the view.
 */
export interface Motion {
  energy: number
  decay: number
  dragging: boolean
  ambient: boolean
  tick: number
}

export function createMotion(): Motion {
  return { energy: 1, decay: PHYSICS.alphaDecay, dragging: false, ambient: false, tick: 0 }
}

function targetOf(motion: Motion): number {
  if (motion.dragging) return PHYSICS.dragEnergy
  return motion.ambient ? PHYSICS.ambientEnergy : 0
}

/** Whether the engine must keep ticking: something holds the energy up, or it is not at rest. */
export function isMoving(motion: Motion): boolean {
  return targetOf(motion) > 0 || motion.energy > PHYSICS.restEnergy
}

/** Raise the energy to at least `energy` (a reheat that never cools a moving layout). */
export function reheat(motion: Motion, energy: number): void {
  motion.energy = Math.max(motion.energy, energy)
}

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
export function elasticLink(motion?: Motion): ElasticLinkForce {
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

  const force = ((d3Alpha: number) => {
    const alpha = motion ? motion.energy : d3Alpha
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

/** A d3 force driven by `motion.energy` instead of the simulation's alpha (methods kept). */
function driven<F extends Force<ForceNode>>(force: F, motion: Motion): F {
  return Object.assign(() => {
    force(motion.energy)
  }, force)
}

/**
 * While the pointer rests over a cooled layout, every free node wanders on its own slow loop
 * around the place it rested at when the wander began. A drag or reheat (energy above twice
 * the ambient level) ends the wander; it starts again from the new resting places.
 */
function ambientDrift(motion: Motion): Force<ForceNode> {
  let nodes: ForceNode[] = []
  let anchors: Map<ForceNode, { x: number; y: number }> | undefined
  let started = 0
  const force = () => {
    if (!motion.ambient || motion.energy > 2 * PHYSICS.ambientEnergy) {
      anchors = undefined
      return
    }
    if (!anchors) {
      anchors = new Map(nodes.map((node) => [node, { x: node.x ?? 0, y: node.y ?? 0 }]))
      started = motion.tick
    }
    const angle = (2 * Math.PI * motion.tick) / PHYSICS.ambientPeriodTicks
    // Eases in over a quarter loop, so the wander never starts with a step.
    const reach =
      PHYSICS.ambientAmplitude *
      Math.min(1, (4 * (motion.tick - started)) / PHYSICS.ambientPeriodTicks)
    nodes.forEach((node, i) => {
      const anchor = anchors?.get(node)
      if (!anchor) return
      const phase = i * 2.39996 // golden angle: neighbours wander out of step
      const x = anchor.x + reach * Math.sin(angle + phase)
      const y = anchor.y + reach * Math.cos(angle + phase)
      node.vx = (node.vx ?? 0) + (x - (node.x ?? 0)) * PHYSICS.ambientPull
      node.vy = (node.vy ?? 0) + (y - (node.y ?? 0)) * PHYSICS.ambientPull
    })
  }
  return Object.assign(force, {
    initialize: (next: ForceNode[]) => {
      nodes = next
      anchors = undefined
    },
  })
}

/** Runs after the other forces each tick: moves the energy toward its target. */
function cooling(motion: Motion): Force<ForceNode> {
  return () => {
    motion.tick += 1
    motion.energy += (targetOf(motion) - motion.energy) * motion.decay
  }
}

/**
 * Replace force-graph's default forces with the `PHYSICS` ones, driven by `motion`: elastic
 * links, charge with a range, collision by node radius (not for `dense` graphs), weak x/y
 * centering instead of the centre force, the ambient drift and the cooling step. Safe to call
 * again when `dense` changes: the links carry over.
 */
export function configureForces(graph: Simulation, motion: Motion, dense = false): void {
  motion.decay = dense ? PHYSICS.denseAlphaDecay : PHYSICS.alphaDecay
  const previous = graph.d3Force('link') as { links?: () => ForceLink[] } | undefined
  graph.d3Force('link', elasticLink(motion).links(previous?.links?.() ?? []))
  const charge = forceManyBody<ForceNode>()
    .strength(PHYSICS.charge)
    .distanceMax(PHYSICS.chargeDistanceMax)
  graph.d3Force('charge', driven(dense ? charge.theta(PHYSICS.denseTheta) : charge, motion))
  graph.d3Force(
    'collide',
    dense ? null : forceCollide<ForceNode>((node) => node.radius + PHYSICS.collidePadding),
  )
  graph.d3Force('center', null)
  graph.d3Force('x', driven(forceX<ForceNode>(0).strength(PHYSICS.centering), motion))
  graph.d3Force('y', driven(forceY<ForceNode>(0).strength(PHYSICS.centering), motion))
  graph.d3Force('ambient', ambientDrift(motion))
  graph.d3Force('cooling', null) // re-added so it stays last
  graph.d3Force('cooling', cooling(motion))
}
