import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CaseSummary } from '@/features/cases'
import type { EntityProfile, Graph, GraphNode } from '@/features/graph'
import { readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

// The canvas needs a real browser; the stub lists what it would draw.
vi.mock('@/features/graph/components/force-graph-view', () => ({
  default: ({ data }: { data: { nodes: { id: string; label: string }[] } }) => (
    <ul aria-label="Drawn nodes">
      {data.nodes.map((node) => (
        <li key={node.id}>{node.label}</li>
      ))}
    </ul>
  ),
}))

const CASE = {
  id: 'case-1',
  reference: 'VX-2026-0142',
  title: 'Fake job offer',
  description: null,
  status: 'open',
  created_at: '2026-09-27T10:00:00Z',
  updated_at: '2026-09-27T10:05:00Z',
  risk_level: 'CRITICAL',
  current_stage: null,
  current_stage_confidence: null,
  predicted_next: [],
  linked_case_count: 1,
  evidence_count: 1,
} satisfies CaseSummary

function node(key: string, label: string, extra: Partial<GraphNode> = {}): GraphNode {
  const [type = '', value = ''] = key.split(/:(.*)/s)
  return {
    key,
    type,
    label,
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

const PHONE = node('Phone:+919876543210', '+91 98••• ••210', {
  risk: 'CRITICAL',
  case_count: 2,
  cross_case: true,
  degree: 2,
})

const CASE_GRAPH: Graph = {
  nodes: [
    node('Case:case-1', 'VX-2026-0142', { risk: 'CRITICAL' }),
    node('Evidence:e1', 'Evidence · text', { degree: 2 }),
    PHONE,
  ],
  edges: [
    {
      id: 'a',
      source: 'Evidence:e1',
      target: 'Case:case-1',
      type: 'PART_OF',
      artifact_id: null,
      case_ids: ['case-1'],
    },
    {
      id: 'b',
      source: 'Evidence:e1',
      target: PHONE.key,
      type: 'MENTIONS',
      artifact_id: 'art-1',
      case_ids: ['case-1'],
    },
  ],
  truncated: false,
  total_nodes: 3,
}

const WORKSPACE_GRAPH: Graph = {
  ...CASE_GRAPH,
  nodes: [
    ...CASE_GRAPH.nodes,
    node('Case:case-2', 'VX-2026-0150'),
    node('Evidence:e2', 'Evidence · chat'),
  ],
  edges: [
    ...CASE_GRAPH.edges,
    {
      id: 'c',
      source: 'Evidence:e2',
      target: PHONE.key,
      type: 'MENTIONS',
      artifact_id: 'art-2',
      case_ids: ['case-2'],
    },
    {
      id: 'd',
      source: 'Evidence:e2',
      target: 'Case:case-2',
      type: 'PART_OF',
      artifact_id: null,
      case_ids: ['case-2'],
    },
  ],
  truncated: true,
  total_nodes: 2400,
}

const SHA = 'a'.repeat(56) + '9f2cb41e'
const PROFILE: EntityProfile = {
  node: PHONE,
  first_seen: '2026-09-20T10:00:00Z',
  last_seen: '2026-09-27T10:00:00Z',
  roles: ['Contact number'],
  cases: [
    {
      id: 'case-1',
      reference: 'VX-2026-0142',
      title: 'Fake job offer',
      risk_level: 'CRITICAL',
      current_stage: null,
      first_seen: '2026-09-27T10:00:00Z',
      last_seen: '2026-09-27T10:00:00Z',
    },
    {
      id: 'case-2',
      reference: 'VX-2026-0150',
      title: 'Task scam',
      risk_level: 'HIGH',
      current_stage: null,
      first_seen: '2026-09-20T10:00:00Z',
      last_seen: '2026-09-20T10:00:00Z',
    },
  ],
  verdicts: [],
  claims: [],
  evidence: [
    {
      artifact_id: 'art-1',
      case_id: 'case-1',
      evidence_id: 'e1',
      evidence_name: 'Pasted text',
      evidence_kind: 'text',
      evidence_sha256: SHA,
      seen_at: '2026-09-27T10:00:00Z',
      excerpt: { text: 'Call HR on +91 98765 43210 today', highlight_start: 11, highlight_end: 26 },
    },
  ],
}

const posted: unknown[] = []

function renderAt(path: string) {
  const api = stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
    [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
    [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([]),
    [`GET /api/v1/cases/${CASE.id}/graph`]: () => Response.json(CASE_GRAPH),
    'GET /api/v1/graph': () => Response.json(WORKSPACE_GRAPH),
    'GET /api/v1/entities/Phone%3A%2B919876543210': () => Response.json(PROFILE),
    'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
    'POST /api/v1/watchlist': async (request) => {
      posted.push(await request.json())
      return Response.json({}, { status: 201 })
    },
  })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return { api, router }
}

describe('Graph tab and page', () => {
  it('shows the case graph and inspects a node found with search', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(900)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600)
    const { api } = renderAt(`/cases/${CASE.id}?tab=graph`)
    const user = userEvent.setup()

    const drawn = await screen.findByRole('list', { name: 'Drawn nodes' })
    expect(within(drawn).getByText('+91 98••• ••210')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Graph', current: 'page' })).toBeInTheDocument()
    const graphCall = api.requests.find((r) => r.url.includes('/graph'))
    expect(graphCall?.url).toContain('depth=2')
    expect(
      screen.getByText('Select a node to see where it appears and the evidence behind it.'),
    ).toBeInTheDocument()

    await user.type(screen.getByRole('combobox', { name: 'Search nodes' }), '98')
    await user.keyboard('{Enter}')

    const inspector = screen.getByRole('complementary', { name: 'Node details' })
    expect(await within(inspector).findByText('Appears in 2 cases')).toBeInTheDocument()
    expect(within(inspector).getByRole('link', { name: 'Task scam' })).toHaveAttribute(
      'href',
      '/cases/case-2',
    )
    expect(within(inspector).getByText('+91 98765 43210', { selector: 'mark' })).toBeInTheDocument()
    expect(within(inspector).getByText(/SHA-256 aaaaaaaa…9f2cb41e/)).toBeInTheDocument()
    expect(within(inspector).getByText('Critical')).toBeInTheDocument()
    expect(within(inspector).getByRole('link', { name: 'Open entity profile' })).toHaveAttribute(
      'href',
      '/entities/Phone%3A%2B919876543210',
    )
    expect(
      within(inspector).getByRole('button', { name: 'Copy the full value' }),
    ).toBeInTheDocument()
  })

  it('adds the selected identifier to the watchlist from the inspector', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(900)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600)
    renderAt(`/cases/${CASE.id}?tab=graph`)
    const user = userEvent.setup()
    await screen.findByRole('list', { name: 'Drawn nodes' })
    await user.type(screen.getByRole('combobox', { name: 'Search nodes' }), '98')
    await user.keyboard('{Enter}')

    await user.click(await screen.findByRole('button', { name: 'Add to watchlist' }))
    const dialog = screen.getByRole('dialog', { name: 'Add to watchlist' })
    expect(within(dialog).getByText('+91 98••• ••210')).toBeInTheDocument()
    await user.type(within(dialog).getByLabelText('Note'), 'Fake HR')
    await user.click(within(dialog).getByRole('button', { name: 'Add to watchlist' }))

    await waitFor(() => {
      expect(posted).toContainEqual({
        type: 'Phone',
        value: '+919876543210',
        status: 'malicious',
        note: 'Fake HR',
      })
    })
  })

  it('switches between the local case graph and the global workspace graph', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(900)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600)
    renderAt(`/cases/${CASE.id}?tab=graph`)
    const user = userEvent.setup()
    await screen.findByRole('list', { name: 'Drawn nodes' })
    expect(screen.getByRole('switch', { name: 'Cross-case links' })).toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: 'Global' }))

    const drawn = await screen.findByText('VX-2026-0150')
    expect(drawn).toBeInTheDocument()
    expect(screen.getByText('Showing the 5 best-connected of 2,400 nodes')).toBeInTheDocument()
    expect(screen.queryByRole('switch', { name: 'Cross-case links' })).not.toBeInTheDocument()
    expect(screen.queryByRole('slider')).not.toBeInTheDocument()
  })

  it('opens the global Graph page from the sidebar', async () => {
    renderAt('/dashboard')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('link', { name: 'Graph' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Graph' })).toBeInTheDocument()
    await user.click(await screen.findByRole('radio', { name: 'List' }))
    expect(screen.getByRole('table', { name: 'Nodes · 5' })).toBeInTheDocument()
  })
})

describe('Empty workspace graph', () => {
  it('offers a first case and no idle inspector (QA-21)', async () => {
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/graph': () =>
        Response.json({ nodes: [], edges: [], truncated: false, total_nodes: 0 }),
    })
    const router = createMemoryRouter(routes, { initialEntries: ['/graph'] })
    render(
      <AppProviders queryClient={createQueryClient()}>
        <RouterProvider router={router} />
      </AppProviders>,
    )

    expect(
      await screen.findByRole('heading', { name: 'The workspace graph is empty' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'New case' })).toHaveAttribute('href', '/cases/new')
    expect(screen.queryByText(/Select a node to see where it appears/)).not.toBeInTheDocument()
  })
})
