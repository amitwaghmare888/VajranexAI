import { fireEvent, render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { EntityProfile, Graph, GraphNode } from '@/features/graph'
import { problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

vi.mock('@/features/graph/components/force-graph-view', () => ({
  default: ({ data }: { data: { nodes: { id: string; label: string }[] } }) => (
    <ul aria-label="Drawn nodes">
      {data.nodes.map((node) => (
        <li key={node.id}>{node.label}</li>
      ))}
    </ul>
  ),
}))

const KEY = 'Domain:technova-careers.in'
const ENCODED = encodeURIComponent(KEY)
const NODE: GraphNode = {
  key: KEY,
  type: 'Domain',
  label: 'technova-careers[.]in',
  value: 'technova-careers.in',
  degree: 3,
  risk: 'CRITICAL',
  case_count: 2,
  cross_case: true,
  threat_intel: [],
  case_id: null,
  watchlist: null,
}

const PROFILE: EntityProfile = {
  node: NODE,
  first_seen: '2026-09-20T10:00:00Z',
  last_seen: '2026-09-27T10:00:00Z',
  roles: ['Link domain', 'Hosting domain'],
  cases: [
    {
      id: 'case-1',
      reference: 'VX-2026-0142',
      title: 'Fake job offer',
      risk_level: 'CRITICAL',
      current_stage: 'S3_PHISHING_DELIVERY',
      first_seen: '2026-09-27T10:00:00Z',
      last_seen: '2026-09-27T10:00:00Z',
    },
    {
      id: 'case-2',
      reference: 'VX-2026-0128',
      title: 'Task scam',
      risk_level: 'HIGH',
      current_stage: null,
      first_seen: '2026-09-20T10:00:00Z',
      last_seen: '2026-09-20T10:00:00Z',
    },
  ],
  verdicts: [
    {
      source: 'Google Safe Browsing',
      verdict: 'malicious',
      score: 0.9,
      checked_at: '2026-09-27T10:01:00Z',
      case_id: 'case-1',
    },
  ],
  claims: [
    {
      id: 'cl-1',
      case_id: 'case-1',
      statement: 'Link technova-careers[.]in is a known phishing URL',
      status: 'CONFIRMED',
      severity: 'CRITICAL',
      confidence: 0.97,
    },
  ],
  evidence: [
    {
      artifact_id: 'a1',
      case_id: 'case-1',
      evidence_id: 'e1',
      evidence_name: 'Pasted text',
      evidence_kind: 'text',
      evidence_sha256: 'b'.repeat(64),
      seen_at: '2026-09-27T10:00:00Z',
      excerpt: { text: 'Apply at technova-careers.in now', highlight_start: 9, highlight_end: 28 },
    },
  ],
}

function hood(depth: number): Graph {
  const nodes = [
    NODE,
    {
      ...NODE,
      key: 'Evidence:e1',
      type: 'Evidence',
      label: 'Evidence · text',
      value: 'e1',
      risk: null,
      cross_case: false,
    },
  ]
  if (depth === 2)
    nodes.push({
      ...NODE,
      key: 'Case:case-1',
      type: 'Case',
      label: 'VX-2026-0142',
      value: 'case-1',
      cross_case: false,
      case_id: 'case-1',
    })
  return {
    nodes,
    edges: [
      {
        id: 'x',
        source: 'Evidence:e1',
        target: KEY,
        type: 'MENTIONS',
        artifact_id: 'a1',
        case_ids: ['case-1'],
      },
    ],
    truncated: false,
    total_nodes: nodes.length,
  }
}

function renderAt(path: string, found = true) {
  const api = stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
    [`GET /api/v1/entities/${ENCODED}`]: () =>
      found ? Response.json(PROFILE) : problem(404, 'not_found', 'Entity not found'),
    [`GET /api/v1/graph/nodes/${ENCODED}/neighbourhood`]: (request) =>
      Response.json(hood(Number(new URL(request.url).searchParams.get('depth')))),
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </AppProviders>,
  )
  return api
}

describe('Entity profile page', () => {
  it('shows the summary, cases, verdicts, claims, evidence and the local graph', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(700)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(460)
    renderAt(`/entities/${ENCODED}`)

    expect(
      await screen.findByRole('heading', { level: 1, name: 'technova-careers[.]in' }),
    ).toBeInTheDocument()
    expect(screen.getByText('· Hosting domain')).toBeInTheDocument()
    const cases = screen.getByRole('region', { name: 'Cases · 2' })
    expect(within(cases).getByRole('link', { name: 'Task scam' })).toHaveAttribute(
      'href',
      '/cases/case-2',
    )
    const intel = screen.getByRole('region', { name: 'Threat intelligence' })
    expect(within(intel).getByText('Google Safe Browsing')).toBeInTheDocument()
    expect(within(intel).getByText('malicious')).toBeInTheDocument()
    const claims = screen.getByRole('region', { name: 'Related claims' })
    expect(
      within(claims).getByText('Link technova-careers[.]in is a known phishing URL'),
    ).toBeInTheDocument()
    expect(within(claims).getByRole('link', { name: 'VX-2026-0142' })).toHaveAttribute(
      'href',
      '/cases/case-1?tab=claims',
    )
    const evidence = screen.getByRole('region', { name: 'Evidence' })
    expect(
      within(evidence).getByText('technova-careers.in', { selector: 'mark' }),
    ).toBeInTheDocument()
    expect(within(evidence).getByText(/SHA-256 bbbbbbbb…bbbbbbbb/)).toBeInTheDocument()

    const drawn = await screen.findByRole('list', { name: 'Drawn nodes' })
    expect(within(drawn).getAllByRole('listitem')).toHaveLength(2)
    const slider = screen.getByRole('slider')
    expect(slider).toHaveAttribute('max', '2')
    fireEvent.change(slider, { target: { value: '2' } })
    expect(await screen.findByText('VX-2026-0142', { selector: 'li' })).toBeInTheDocument()
  })

  it('says when no case mentions the entity', async () => {
    renderAt(`/entities/${ENCODED}`, false)

    expect(await screen.findByText('Entity not found')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open the graph' })).toHaveAttribute('href', '/graph')
  })
})
