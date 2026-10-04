import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { Campaign } from '@/features/campaigns'
import type { Graph } from '@/features/graph'
import { readyBody, sessionOf, stubApi } from '@/test/fake-api'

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

function campaign(id: string, name: string, risk: string, stage: string): Campaign {
  return {
    id,
    name,
    risk,
    cases: [
      {
        id: `${id}-1`,
        reference: 'VX-2026-0142',
        title: 'Fake job offer',
        risk_level: risk,
        current_stage: stage,
        predicted_next: [{ stage: 'S8_MONEY_MOVEMENT', probability: 0.7 }],
        created_at: '2026-09-01T10:00:00Z',
        updated_at: '2026-09-02T10:00:00Z',
      },
      {
        id: `${id}-2`,
        reference: 'VX-2026-0128',
        title: 'Joining fee request',
        risk_level: 'HIGH',
        current_stage: stage,
        predicted_next: [],
        created_at: '2026-09-20T10:00:00Z',
        updated_at: '2026-09-23T10:00:00Z',
      },
    ],
    shared_identifiers: [
      { key: 'Phone:+919876543210', type: 'Phone', label: '+91 98••• ••210', case_count: 2 },
    ],
    identifier_links: 1,
    text_links: 0,
    links: [
      { a: `${id}-1`, b: `${id}-2`, reason: 'identifier', label: '+91 98••• ••210', score: 1 },
    ],
    dominant_stage: stage,
    stage_distribution: { [stage]: 2 },
    first_seen: '2026-09-01T10:00:00Z',
    last_seen: '2026-09-23T10:00:00Z',
    active_days: 23,
  }
}

const CAMPAIGNS = [
  campaign('c1', 'TechNova Solutions Pvt Ltd', 'CRITICAL', 'S6_ACCOUNT_TAKEOVER'),
  campaign('c2', 'bitprofit-india[.]xyz', 'HIGH', 'S7_FINANCIAL_EXPLOITATION'),
]

function graphOf(id: string): Graph {
  const node = (key: string, label: string) => ({
    key,
    type: key.split(':')[0] ?? '',
    label,
    value: key.split(':')[1] ?? '',
    degree: 1,
    risk: null,
    case_count: 2,
    cross_case: true,
    threat_intel: [],
    case_id: null,
    watchlist: null,
  })
  return {
    nodes: [node(`Case:${id}-1`, `${id} first`), node('Phone:+919876543210', '+91 98••• ••210')],
    edges: [
      {
        id: 'e',
        source: `Case:${id}-1`,
        target: 'Phone:+919876543210',
        type: 'SHARES',
        artifact_id: null,
        case_ids: [`${id}-1`],
      },
    ],
    truncated: false,
    total_nodes: 2,
  }
}

function renderAt(items: Campaign[], path = '/campaigns') {
  const api = stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/notifications': () => Response.json({ items: [], unread: 0 }),
    'GET /api/v1/campaigns': () => Response.json(items),
    'GET /api/v1/campaigns/c1/graph': () => Response.json(graphOf('c1')),
    'GET /api/v1/campaigns/c2/graph': () => Response.json(graphOf('c2')),
  })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return { api, router }
}

function sizeCanvas() {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(600)
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(380)
}

describe('Campaigns page', () => {
  it('lists campaigns and shows the selected one with its graph and member cases', async () => {
    sizeCanvas()
    renderAt(CAMPAIGNS)
    const user = userEvent.setup()

    const first = await screen.findByRole('article', { name: 'TechNova Solutions Pvt Ltd' })
    expect(
      within(first).getByText(/2 cases · 1 shared identifier · active 23 days/),
    ).toBeInTheDocument()
    expect(within(first).getByText('Critical')).toBeInTheDocument()
    expect(within(first).getByText(/Most cases at/)).toHaveTextContent(
      'Most cases at S6 Account takeover',
    )
    expect(within(first).getByText('+91 98••• ••210')).toBeInTheDocument()
    const detail = screen.getByRole('region', { name: 'TechNova Solutions Pvt Ltd details' })
    expect(await within(detail).findByText('c1 first')).toBeInTheDocument()
    expect(within(detail).getByRole('link', { name: /Joining fee request/ })).toHaveAttribute(
      'href',
      '/cases/c1-2',
    )

    // Clicking a card's body previews it in the side panel.
    await user.click(screen.getByRole('article', { name: 'bitprofit-india[.]xyz' }))

    const other = screen.getByRole('region', { name: 'bitprofit-india[.]xyz details' })
    expect(await within(other).findByText('c2 first')).toBeInTheDocument()
  })

  it('explains when no campaign has been detected', async () => {
    renderAt([])

    expect(await screen.findByText('No campaigns detected yet')).toBeInTheDocument()
  })

  it('opens a campaign on its own page from "View campaign"', async () => {
    sizeCanvas()
    const { router } = renderAt(CAMPAIGNS)
    const user = userEvent.setup()

    await user.click(
      await screen.findByRole('link', { name: 'View campaign bitprofit-india[.]xyz' }),
    )

    expect(router.state.location.pathname).toBe('/campaigns/c2')
    expect(
      await screen.findByRole('heading', { level: 1, name: /bitprofit-india\[\.\]xyz/ }),
    ).toBeInTheDocument()
  })

  it('counts similar-message links with a correct plural', async () => {
    renderAt([
      { ...campaign('c1', 'TechNova', 'HIGH', 'S7_FINANCIAL_EXPLOITATION'), text_links: 1 },
    ])

    const card = await screen.findByRole('article', { name: 'TechNova' })
    expect(within(card).getByText(/1 similar-message link · active/)).toBeInTheDocument()
  })
})

describe('Campaign page', () => {
  it('shows the header, identifiers, graph, member cases and how they are linked', async () => {
    sizeCanvas()
    renderAt(CAMPAIGNS, '/campaigns/c1')

    expect(
      await screen.findByRole('heading', { level: 1, name: /TechNova Solutions Pvt Ltd/ }),
    ).toBeInTheDocument()
    expect(screen.getByText('2 cases · 1 shared identifier · active 23 days')).toBeInTheDocument()
    const crumbs = within(screen.getByRole('navigation', { name: 'breadcrumb' }))
    expect(crumbs.getByRole('link', { name: 'Campaigns' })).toHaveAttribute('href', '/campaigns')
    expect(crumbs.getByText('TechNova Solutions Pvt Ltd')).toBeInTheDocument()

    const identifiers = within(screen.getByRole('region', { name: 'Shared identifiers' }))
    expect(identifiers.getByRole('link', { name: /98••• ••210/ })).toHaveAttribute(
      'href',
      '/entities/Phone%3A%2B919876543210',
    )
    expect(await screen.findByText('c1 first')).toBeInTheDocument()
    const members = within(screen.getByRole('region', { name: 'Member cases · 2' }))
    expect(members.getByRole('link', { name: 'Joining fee request' })).toHaveAttribute(
      'href',
      '/cases/c1-2',
    )
    expect(members.getByText('0.70')).toBeInTheDocument()
    const links = within(screen.getByRole('list', { name: 'How the cases are linked' }))
    expect(links.getByRole('link', { name: 'VX-2026-0142' })).toHaveAttribute('href', '/cases/c1-1')
    expect(links.getByText('share')).toBeInTheDocument()
  })

  it('says when a campaign no longer exists, with a way back', async () => {
    renderAt(CAMPAIGNS, '/campaigns/gone')

    expect(
      await screen.findByRole('heading', { name: 'This campaign no longer exists' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to campaigns' })).toHaveAttribute(
      'href',
      '/campaigns',
    )
  })

  it('lists each pair of cases once, with everything they share', async () => {
    const base = campaign('c1', 'TechNova', 'HIGH', 'S7_FINANCIAL_EXPLOITATION')
    renderAt(
      [
        {
          ...base,
          links: [
            { a: 'c1-2', b: 'c1-1', reason: 'identifier', label: '+91 98••• ••210', score: 1 },
            { a: 'c1-1', b: 'c1-2', reason: 'identifier', label: 'hr.technova@okaxis', score: 1 },
            { a: 'c1-1', b: 'c1-2', reason: 'text', label: null, score: 0.61 },
          ],
        },
      ],
      '/campaigns/c1',
    )

    const links = await screen.findByRole('list', { name: 'How the cases are linked' })
    const [row, ...rest] = within(links).getAllByRole('listitem')
    expect(rest).toHaveLength(0)
    expect(row).toHaveTextContent(
      'VX-2026-0142 and VX-2026-0128 share +91 98••• ••210, hr.technova@okaxis and carry similar messages 0.61',
    )
  })
})
