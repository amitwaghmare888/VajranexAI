import type { Graph, GraphNode } from '../types'

/** A graph node as the force layout holds it: the API node plus layout state. */
export interface ForceNode extends GraphNode {
  id: string
  radius: number
  x?: number
  y?: number
  vx?: number
  vy?: number
  fx?: number
  fy?: number
}

/** force-graph replaces `source` and `target` ids with the node objects once it starts. */
export interface ForceLink {
  id: string
  source: string | ForceNode
  target: string | ForceNode
  type: string
  artifactId: string | null
  caseIds: string[]
}

export interface ForceData {
  nodes: ForceNode[]
  links: ForceLink[]
}

const MIN_RADIUS = 4
const MAX_RADIUS = 18
const SPREAD = 24 // seeded layout: disc radius per sqrt(node count)

/** Node radius from its degree: well-connected nodes are larger, within a readable range. */
export function nodeRadius(degree: number): number {
  return Math.min(MAX_RADIUS, MIN_RADIUS + 2 * Math.sqrt(degree))
}

/** The key of a link end, before or after force-graph resolved it to a node. */
export function endKey(end: string | ForceNode): string {
  return typeof end === 'string' ? end : end.id
}

/**
 * Map the API graph to force-graph data. Every node starts at a position derived from its key,
 * so the first layout (and any screenshot of it) is the same on every load.
 */
export function toForceData(graph: Graph): ForceData {
  const spread = SPREAD * Math.sqrt(Math.max(graph.nodes.length, 1))
  return {
    nodes: graph.nodes.map((node) => {
      const random = mulberry32(hash(node.key))
      const angle = random() * 2 * Math.PI
      const distance = Math.sqrt(random()) * spread
      return {
        ...node,
        id: node.key,
        radius: nodeRadius(node.degree),
        x: Math.cos(angle) * distance,
        y: Math.sin(angle) * distance,
      }
    }),
    links: graph.edges.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      type: edge.type,
      artifactId: edge.artifact_id,
      caseIds: edge.case_ids,
    })),
  }
}

/**
 * Fold freshly mapped data into the layout already on screen. Nodes and links keep their
 * objects by key (so position, velocity and pins carry over) and take the new details; only new
 * nodes keep the seeded position from `toForceData`. When the keys are unchanged the previous
 * object is returned, so force-graph sees no new graph and does not relayout. Mutates
 * `previous`'s nodes and links, as force-graph does.
 */
export function mergeForceData(previous: ForceData | undefined, next: ForceData): ForceData {
  if (!previous) return next
  const oldNodes = new Map(previous.nodes.map((node) => [node.id, node]))
  const oldLinks = new Map(previous.links.map((link) => [link.id, link]))
  const nodes = next.nodes.map((node) => {
    const old = oldNodes.get(node.id)
    return old ? Object.assign(old, node, { x: old.x, y: old.y }) : node
  })
  const links = next.links.map((link) => {
    const old = oldLinks.get(link.id)
    return old ? Object.assign(old, link, { source: old.source, target: old.target }) : link
  })
  const same =
    nodes.length === previous.nodes.length &&
    links.length === previous.links.length &&
    nodes.every((node) => oldNodes.has(node.id)) &&
    links.every((link) => oldLinks.has(link.id))
  return same ? previous : { nodes, links }
}

export interface GraphFilter {
  /** Node types to leave out (their links go too). */
  hiddenTypes: ReadonlySet<string>
  /** Show links seen only in other cases (and the nodes they reach). */
  crossCase: boolean
  /** The case whose own links always stay; without it, cross-case filtering is off. */
  focusCaseId?: string
}

/**
 * The nodes and links to draw. Node and link objects are passed through (never copied) so the
 * layout keeps their positions when a filter changes.
 */
export function filterGraph(data: ForceData, filter: GraphFilter): ForceData {
  const visible = new Set(
    data.nodes.filter((node) => !filter.hiddenTypes.has(node.type)).map((node) => node.id),
  )
  const ownOnly = !filter.crossCase && filter.focusCaseId !== undefined
  const links = data.links.filter(
    (link) =>
      visible.has(endKey(link.source)) &&
      visible.has(endKey(link.target)) &&
      (!ownOnly || link.caseIds.includes(filter.focusCaseId ?? '')),
  )
  if (!ownOnly) {
    return { nodes: data.nodes.filter((node) => visible.has(node.id)), links }
  }
  const reached = new Set(links.flatMap((link) => [endKey(link.source), endKey(link.target)]))
  return { nodes: data.nodes.filter((node) => reached.has(node.id)), links }
}

export interface Highlight {
  nodes: ReadonlySet<string>
  links: ReadonlySet<string>
}

export const NO_HIGHLIGHT: Highlight = { nodes: new Set(), links: new Set() }

/** A node, its links and its neighbours (the rest of the graph dims). */
export function highlightOf(key: string | null, links: readonly ForceLink[]): Highlight {
  if (key === null) return NO_HIGHLIGHT
  const nodes = new Set([key])
  const ids = new Set<string>()
  for (const link of links) {
    const source = endKey(link.source)
    const target = endKey(link.target)
    if (source === key || target === key) {
      nodes.add(source)
      nodes.add(target)
      ids.add(link.id)
    }
  }
  return { nodes, links: ids }
}

/**
 * Nodes matching `query` in their label, value or type (case-insensitive): label prefixes
 * first, then other matches, each group by degree. At most `limit`.
 */
export function searchNodes<T extends GraphNode>(
  nodes: readonly T[],
  query: string,
  limit = 8,
): T[] {
  const needle = query.trim().toLowerCase()
  if (!needle) return []
  const scored: [number, T][] = []
  for (const node of nodes) {
    const label = node.label.toLowerCase()
    if (label.startsWith(needle)) scored.push([0, node])
    else if (
      label.includes(needle) ||
      node.value.toLowerCase().includes(needle) ||
      node.type.toLowerCase() === needle
    )
      scored.push([1, node])
  }
  scored.sort(
    (a, b) => a[0] - b[0] || b[1].degree - a[1].degree || a[1].key.localeCompare(b[1].key),
  )
  return scored.slice(0, limit).map(([, node]) => node)
}

/**
 * Fix the user's pinned nodes (and every node while the layout is `frozen`, physics off) where
 * they are, and release the rest into the simulation. Mutates the layout nodes, as force-graph
 * expects. Returns whether any node was released (the simulation then needs a reheat).
 */
export function applyPins(
  nodes: ForceNode[],
  pinned: ReadonlySet<string>,
  frozen: boolean,
): boolean {
  let released = false
  for (const node of nodes) {
    const fixed = frozen || pinned.has(node.id)
    released ||= !fixed && node.fx !== undefined
    node.fx = fixed ? (node.fx ?? node.x) : undefined
    node.fy = fixed ? (node.fy ?? node.y) : undefined
  }
  return released
}

/**
 * A dragged node is dropped: it stays where it was dropped when `keep` (Shift+drag, already
 * pinned, or physics off), otherwise it rejoins the simulation.
 */
export function dropNode(node: ForceNode, keep: boolean): void {
  node.fx = keep ? node.x : undefined
  node.fy = keep ? node.y : undefined
}

/** Node types present in the graph, in a stable display order. */
export function typesIn(nodes: readonly GraphNode[]): string[] {
  return [...new Set(nodes.map((node) => node.type))].sort((a, b) => a.localeCompare(b))
}

function hash(value: string): number {
  let h = 2166136261 // FNV-1a
  for (let i = 0; i < value.length; i++) {
    h ^= value.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

function mulberry32(seed: number): () => number {
  let state = seed
  return () => {
    state = (state + 0x6d2b79f5) | 0
    let t = Math.imul(state ^ (state >>> 15), 1 | state)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
