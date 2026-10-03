import { describe, expect, it } from 'vitest'

import type { Graph, GraphNode } from '../types'
import {
  applyPins,
  dropNode,
  filterGraph,
  highlightOf,
  mergeForceData,
  nodeRadius,
  searchNodes,
  toForceData,
  typesIn,
} from './graph-model'

function node(key: string, extra: Partial<GraphNode> = {}): GraphNode {
  const [type = 'Phone', value = key] = key.split(':', 2)
  return {
    key,
    type,
    label: value,
    value,
    degree: 1,
    risk: null,
    case_count: 1,
    cross_case: false,
    threat_intel: [],
    case_id: type === 'Case' ? value : null,
    watchlist: null,
    ...extra,
  }
}

function edge(source: string, target: string, caseIds = ['c1'], type = 'MENTIONS') {
  return {
    id: `${source}|${type}|${target}`,
    source,
    target,
    type,
    artifact_id: null,
    case_ids: caseIds,
  }
}

const GRAPH: Graph = {
  nodes: [
    node('Case:c1', { degree: 1 }),
    node('Evidence:e1', { degree: 3 }),
    node('Phone:+919876543210', {
      label: '+91 98••• ••210',
      degree: 2,
      cross_case: true,
    }),
    node('Domain:technova-careers.in', { label: 'technova-careers[.]in' }),
    node('Evidence:e2', { degree: 2 }),
    node('Case:c2'),
  ],
  edges: [
    edge('Evidence:e1', 'Case:c1', ['c1'], 'PART_OF'),
    edge('Evidence:e1', 'Phone:+919876543210'),
    edge('Evidence:e1', 'Domain:technova-careers.in'),
    edge('Evidence:e2', 'Phone:+919876543210', ['c2']),
    edge('Evidence:e2', 'Case:c2', ['c2'], 'PART_OF'),
  ],
  truncated: false,
  total_nodes: 6,
}

describe('toForceData', () => {
  it('keeps the API fields, sizes nodes by degree and seeds stable positions', () => {
    const first = toForceData(GRAPH)
    const again = toForceData(GRAPH)

    const phone = first.nodes.find((n) => n.id === 'Phone:+919876543210')
    expect(phone).toMatchObject({
      label: '+91 98••• ••210',
      cross_case: true,
      radius: nodeRadius(2),
    })
    expect(first.nodes.map((n) => [n.x, n.y])).toEqual(again.nodes.map((n) => [n.x, n.y]))
    expect(new Set(first.nodes.map((n) => n.x)).size).toBe(first.nodes.length)
    expect(first.links[0]).toMatchObject({
      source: 'Evidence:e1',
      target: 'Case:c1',
      type: 'PART_OF',
    })
  })

  it('grows node size with degree within bounds', () => {
    expect(nodeRadius(0)).toBe(4)
    expect(nodeRadius(4)).toBeGreaterThan(nodeRadius(1))
    expect(nodeRadius(10_000)).toBe(18)
  })
})

describe('filterGraph', () => {
  const data = toForceData(GRAPH)

  it('hides a type and every link touching it, passing the same objects through', () => {
    const shown = filterGraph(data, { hiddenTypes: new Set(['Domain']), crossCase: true })

    expect(shown.nodes.map((n) => n.id)).not.toContain('Domain:technova-careers.in')
    expect(shown.links.some((l) => l.target === 'Domain:technova-careers.in')).toBe(false)
    expect(shown.nodes[0]).toBe(data.nodes[0])
  })

  it('without cross-case links keeps only the focus case and what it reaches', () => {
    const own = filterGraph(data, { hiddenTypes: new Set(), crossCase: false, focusCaseId: 'c1' })

    expect(own.nodes.map((n) => n.id).sort()).toEqual([
      'Case:c1',
      'Domain:technova-careers.in',
      'Evidence:e1',
      'Phone:+919876543210',
    ])
    expect(own.links).toHaveLength(3)
  })

  it('ignores the cross-case switch without a focus case (the workspace graph)', () => {
    const all = filterGraph(data, { hiddenTypes: new Set(), crossCase: false })

    expect(all.nodes).toHaveLength(6)
    expect(all.links).toHaveLength(5)
  })
})

describe('highlightOf', () => {
  it('is the node, its neighbours and its links', () => {
    const { links } = toForceData(GRAPH)

    const lit = highlightOf('Phone:+919876543210', links)

    expect([...lit.nodes].sort()).toEqual(['Evidence:e1', 'Evidence:e2', 'Phone:+919876543210'])
    expect([...lit.links].sort()).toEqual([
      'Evidence:e1|MENTIONS|Phone:+919876543210',
      'Evidence:e2|MENTIONS|Phone:+919876543210',
    ])
    expect(highlightOf(null, links).nodes.size).toBe(0)
  })

  it('works on links force-graph has already resolved to node objects', () => {
    const data = toForceData(GRAPH)
    const byId = new Map(data.nodes.map((n) => [n.id, n]))
    const resolved = data.links.map((l) => ({
      ...l,
      source: byId.get(l.source as string) ?? l.source,
      target: byId.get(l.target as string) ?? l.target,
    }))

    expect(highlightOf('Case:c2', resolved).nodes).toEqual(new Set(['Case:c2', 'Evidence:e2']))
  })
})

describe('searchNodes', () => {
  it('ranks label prefixes first, then any match by degree, case-insensitively', () => {
    const found = searchNodes(GRAPH.nodes, 'TECH')
    expect(found.map((n) => n.key)).toEqual(['Domain:technova-careers.in'])

    const byValue = searchNodes(GRAPH.nodes, '98765')
    expect(byValue.map((n) => n.key)).toEqual(['Phone:+919876543210'])

    const byType = searchNodes(GRAPH.nodes, 'evidence')
    expect(byType.map((n) => n.key)).toEqual(['Evidence:e1', 'Evidence:e2'])
    expect(searchNodes(GRAPH.nodes, '  ')).toEqual([])
  })

  it('lists node types once, sorted', () => {
    expect(typesIn(GRAPH.nodes)).toEqual(['Case', 'Domain', 'Evidence', 'Phone'])
  })
})

describe('applyPins', () => {
  it('fixes user pins, freezes every node while physics is off and releases the rest', () => {
    const { nodes } = toForceData(GRAPH)
    const [first, second] = nodes
    if (!first || !second) throw new Error('fixture')
    second.fx = 7
    second.fy = 8
    const pinned = new Set([second.id])

    expect(applyPins(nodes, pinned, true)).toBe(false)
    expect([first.fx, first.fy]).toEqual([first.x, first.y])
    expect([second.fx, second.fy]).toEqual([7, 8])

    expect(applyPins(nodes, pinned, false)).toBe(true) // the first node was released
    expect(first.fx).toBeUndefined()
    expect(second.fx).toBe(7)

    expect(applyPins(nodes, new Set(), false)).toBe(true) // unpinned
    expect([second.fx, second.fy]).toEqual([undefined, undefined])
    expect(applyPins(nodes, new Set(), false)).toBe(false) // nothing left to release
  })
})

describe('dropNode', () => {
  it('releases a dropped node into the simulation unless it is kept', () => {
    const [dropped] = toForceData(GRAPH).nodes
    if (!dropped) throw new Error('fixture')
    dropped.fx = 1 // force-graph fixes a node while it is dragged
    dropped.fy = 2
    dropNode(dropped, false)
    expect([dropped.fx, dropped.fy]).toEqual([undefined, undefined])

    dropNode(dropped, true)
    expect([dropped.fx, dropped.fy]).toEqual([dropped.x, dropped.y])
  })
})

describe('mergeForceData', () => {
  it('keeps the same data object when only node details changed', () => {
    const previous = toForceData(GRAPH)
    const phone = previous.nodes.find((n) => n.type === 'Phone')
    if (!phone) throw new Error('fixture')
    Object.assign(phone, { x: 300, y: -40, vx: 1.5, vy: -0.5 })
    const watched = {
      ...GRAPH,
      nodes: GRAPH.nodes.map((n) =>
        n.key === phone.key
          ? { ...n, watchlist: { entry_id: 'w1', status: 'malicious', note: '' } }
          : n,
      ),
    }

    const merged = mergeForceData(previous, toForceData(watched))
    expect(merged).toBe(previous)
    expect(phone.watchlist?.entry_id).toBe('w1')
    expect([phone.x, phone.y, phone.vx, phone.vy]).toEqual([300, -40, 1.5, -0.5])
  })

  it('carries positions over by key and seeds only new nodes', () => {
    const previous = toForceData({
      ...GRAPH,
      nodes: GRAPH.nodes.slice(0, 4),
      edges: GRAPH.edges.slice(0, 3),
    })
    const kept = previous.nodes[1]
    if (!kept) throw new Error('fixture')
    Object.assign(kept, { x: 500, y: 600, vx: 2, vy: 3, fx: 500, fy: 600 })
    const next = toForceData(GRAPH)

    const merged = mergeForceData(previous, next)
    expect(merged).not.toBe(previous)
    expect(merged.nodes).toHaveLength(GRAPH.nodes.length)
    expect(merged.nodes[1]).toBe(kept) // the same object: position, velocity and pin carried over
    expect([kept.x, kept.y, kept.vx, kept.vy, kept.fx]).toEqual([500, 600, 2, 3, 500])
    const added = merged.nodes.find((n) => n.id === 'Evidence:e2')
    expect(added).toBe(next.nodes.find((n) => n.id === 'Evidence:e2')) // seeded by toForceData
    expect(merged.links.map((l) => l.id)).toEqual(GRAPH.edges.map((e) => e.id))
  })

  it('returns the new data when there is nothing to merge with', () => {
    const next = toForceData(GRAPH)
    expect(mergeForceData(undefined, next)).toBe(next)
  })
})
