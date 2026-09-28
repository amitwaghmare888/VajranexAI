import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import type { CaseReport, CaseSummary } from '@/features/cases'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

const CASE: CaseSummary = {
  id: 'case-0142-abcd',
  reference: 'VX-2026-0142',
  title: 'Fake job offer via WhatsApp',
  description: null,
  status: 'open',
  created_at: '2026-09-27T10:00:00Z',
  updated_at: '2026-09-27T10:05:00Z',
  risk_level: 'HIGH',
  current_stage: 'S2_SOCIAL_ENGINEERING',
  current_stage_confidence: 0.93,
  predicted_next: [{ stage: 'S7_FINANCIAL_EXPLOITATION', probability: 0.47 }],
  linked_case_count: 1,
  evidence_count: 1,
}

const REPORT: CaseReport = {
  case_id: CASE.id,
  run_id: 'run-1',
  generated_at: '2026-09-27T10:05:00Z',
  risk_level: 'HIGH',
  risk_rationale: ['Confirmed: Message shows coordinated scam indicators (confidence 0.97)'],
  current_stage: {
    id: 'S2_SOCIAL_ENGINEERING',
    name: 'Social engineering',
    confidence: 0.93,
    artifact_ids: [],
    reached: true,
  },
  reached_stages: ['S1_INITIAL_CONTACT', 'S2_SOCIAL_ENGINEERING'],
  predicted_next: [
    {
      id: 'S7_FINANCIAL_EXPLOITATION',
      name: 'Financial exploitation',
      probability: 0.47,
      because: ['A payment identifier (UPI ID, account or amount) is present'],
    },
  ],
  claims: [
    {
      id: 'c1',
      statement: 'Message shows coordinated scam indicators',
      status: 'CONFIRMED',
      severity: 'HIGH',
      confidence: 0.97,
      stage: null,
      mitre_ids: ['T1566'],
      support: [
        {
          artifact_id: 'a1',
          tool: 'scam_patterns',
          family: 'lexical',
          excerpt: 'interview waived',
        },
      ],
    },
  ],
  identifiers: [
    {
      type: 'Account',
      value: 'hr.technova@okaxis',
      label: 'hr.technova@okaxis',
      other_case_ids: [],
    },
  ],
  entities_summary: { Account: 1 },
  recommended_actions: ['Do not pay any fee or deposit.'],
  limitations: ['LLM extraction was off (offline mode).'],
  narrative: 'Overall risk is high.',
  narrative_source: 'template',
  narrative_model: null,
  narrative_pending: false,
}

const RUN = {
  id: 'run-1',
  case_id: CASE.id,
  status: 'succeeded',
  current_node: null,
  error: null,
  created_at: '2026-09-27T10:00:00Z',
  started_at: '2026-09-27T10:00:01Z',
  finished_at: '2026-09-27T10:00:05Z',
}

class FakeEventSource {
  static last: FakeEventSource | undefined
  listeners: ((event: MessageEvent<string>) => void)[] = []
  closed = false
  readonly url: string
  constructor(url: string) {
    this.url = url
    FakeEventSource.last = this
  }
  addEventListener(_type: string, listener: (event: MessageEvent<string>) => void) {
    this.listeners.push(listener)
  }
  removeEventListener() {
    this.listeners = []
  }
  close() {
    this.closed = true
  }
  emit(seq: number, node: string, status: string, message = '', duration_ms?: number) {
    const data = JSON.stringify({
      seq,
      node,
      status,
      message,
      duration_ms,
      created_at: '2026-09-27T10:00:01Z',
    })
    for (const listener of this.listeners) listener(new MessageEvent('progress', { data }))
  }
}

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return router
}

const shell = {
  'GET /api/v1/auth/session': sessionOf(),
  'GET /health/ready': () => Response.json(readyBody),
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Cases list', () => {
  it('shows each case with risk, stages and counts', async () => {
    stubApi({
      ...shell,
      'GET /api/v1/cases': () => Response.json({ items: [CASE], next_cursor: null }),
    })

    renderAt('/cases')

    const row = (await screen.findByRole('link', { name: CASE.title })).closest('tr')
    if (!row) throw new Error('no row')
    const cells = within(row)
    expect(cells.getByText('High')).toBeInTheDocument()
    expect(cells.getByText('Social eng.')).toBeInTheDocument()
    expect(cells.getByText('0.47')).toBeInTheDocument()
    expect(cells.getByText('VX-2026-0142')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Next/ })).toBeDisabled()
  })

  it('offers to create the first case when there are none', async () => {
    stubApi({
      ...shell,
      'GET /api/v1/cases': () => Response.json({ items: [], next_cursor: null }),
    })

    renderAt('/cases')

    expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'New case' })).toHaveAttribute('href', '/cases/new')
  })

  it('shows an error with a retry', async () => {
    stubApi({ ...shell, 'GET /api/v1/cases': () => problem(500, 'internal_error', 'Boom') })

    renderAt('/cases')

    expect(await screen.findByText('Cases could not be loaded.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })

  it('filters by the stage and identifier in the URL, and clears them', async () => {
    const { requests } = stubApi({
      ...shell,
      'GET /api/v1/cases': () => Response.json({ items: [], next_cursor: null }),
    })

    const router = renderAt('/cases?stage=S6_ACCOUNT_TAKEOVER&entity=Phone%3A%2B919876543210')

    expect(await screen.findByRole('heading', { name: 'No matching cases' })).toBeInTheDocument()
    const query = new URL(requests.find((r) => r.url.includes('/api/v1/cases'))?.url ?? '')
      .searchParams
    expect(query.get('stage')).toBe('S6_ACCOUNT_TAKEOVER')
    expect(query.get('entity')).toBe('Phone:+919876543210')
    const filters = screen.getByLabelText('Active filters')
    expect(filters).toHaveTextContent('S6 Account takeover')
    expect(filters).toHaveTextContent('Phone ••210')

    await userEvent.click(within(filters).getByRole('button', { name: 'Clear filters' }))
    expect(router.state.location.search).toBe('')
    expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
  })
})

describe('New case', () => {
  it('creates the case, adds the evidence, starts the run and opens the case', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    const { requests } = stubApi({
      ...shell,
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/cases': () => Response.json(CASE, { status: 201 }),
      [`POST /api/v1/cases/${CASE.id}/evidence`]: () => Response.json({}, { status: 201 }),
      [`POST /api/v1/cases/${CASE.id}/investigations`]: () => Response.json(RUN, { status: 202 }),
      [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
      [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([RUN]),
      [`GET /api/v1/cases/${CASE.id}/report`]: () => Response.json(REPORT),
    })
    const router = renderAt('/cases/new')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Case title'), 'Fake job offer')
    await user.type(screen.getByLabelText('Evidence text'), 'Pay the registration fee now')
    await user.click(screen.getByRole('button', { name: 'Run investigation' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/cases/${CASE.id}`)
    })
    const posts = requests.filter((r) => r.method === 'POST').map((r) => new URL(r.url).pathname)
    expect(posts).toEqual([
      '/api/v1/cases',
      `/api/v1/cases/${CASE.id}/evidence`,
      `/api/v1/cases/${CASE.id}/investigations`,
    ])
  })

  it('validates the required fields', async () => {
    stubApi(shell)
    renderAt('/cases/new')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Run investigation' }))
    expect(await screen.findByText('Give the case a title')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Case title'), 'Fake job offer')
    await user.click(screen.getByRole('button', { name: 'Run investigation' }))
    expect(await screen.findByText('Add at least one file, message or URL')).toBeInTheDocument()
  })
})

describe('Case workspace', () => {
  const caseRoutes = {
    ...shell,
    [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
    [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([RUN]),
    [`GET /api/v1/cases/${CASE.id}/report`]: () => Response.json(REPORT),
  }

  it('shows lifecycle, claims, prediction, identifiers and the live timeline', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    stubApi(caseRoutes)

    renderAt(`/cases/${CASE.id}`)

    expect(await screen.findByText('Message shows coordinated scam indicators')).toBeInTheDocument()
    expect(screen.getByText('Current stage:', { exact: false })).toHaveTextContent(
      'Social engineering',
    )
    expect(
      screen.getByText('A payment identifier (UPI ID, account or amount) is present'),
    ).toBeInTheDocument()
    expect(screen.getByText('hr.technova@okaxis')).toBeInTheDocument()
    // Reference in the header and the breadcrumb ("Cases / VX-2026-0142").
    const crumbs = screen.getByRole('navigation', { name: 'breadcrumb' })
    expect(within(crumbs).getByRole('link', { name: 'Cases' })).toHaveAttribute('href', '/cases')
    expect(within(crumbs).getByText('VX-2026-0142')).toBeInTheDocument()
    expect(screen.getAllByText('VX-2026-0142')).toHaveLength(2)

    const source = FakeEventSource.last
    if (!source) throw new Error('no event source')
    expect(source.url).toContain('/api/v1/investigations/run-1/events')
    source.emit(1, 'run', 'started', 'Investigation started')
    source.emit(2, 'ingest', 'started', 'Verifying')
    source.emit(3, 'ingest', 'succeeded', 'Verified 1 evidence item(s)')
    source.emit(4, 'run', 'succeeded', 'Investigation complete')

    expect(await screen.findByText('Verified 1 evidence item(s)')).toBeInTheDocument()
    expect(screen.getByText('Investigation complete')).toBeInTheDocument()
    expect(source.closed).toBe(true)
  })

  it('keeps listening after the run for the LLM narrative, then refetches the report', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    const { requests } = stubApi(caseRoutes)

    renderAt(`/cases/${CASE.id}`)
    await screen.findByText('Message shows coordinated scam indicators')
    const source = FakeEventSource.last
    if (!source) throw new Error('no event source')
    const reportFetches = () =>
      requests.filter((r) => new URL(r.url).pathname.endsWith('/report')).length

    source.emit(1, 'run', 'started', 'Investigation started')
    source.emit(2, 'narrative', 'started', 'Writing the narrative')
    source.emit(3, 'run', 'succeeded', 'Investigation complete', 850)
    expect(await screen.findByText('Writing the narrative…')).toBeInTheDocument()
    expect(screen.getByText('Investigation complete in 850 ms')).toBeInTheDocument()
    expect(source.closed).toBe(false)
    const before = reportFetches()

    source.emit(4, 'narrative', 'succeeded', 'Narrative written by gpt-oss-20b', 1200)

    expect(await screen.findByText('Narrative written by gpt-oss-20b in 1.2 s')).toBeInTheDocument()
    expect(source.closed).toBe(true)
    await waitFor(() => {
      expect(reportFetches()).toBeGreaterThan(before)
    })
  })

  it('renders the report tab with evidence excerpts as text', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    stubApi(caseRoutes)

    renderAt(`/cases/${CASE.id}?tab=report`)

    expect(await screen.findByText('Overall risk is high.')).toBeInTheDocument()
    expect(screen.getByText('interview waived')).toBeInTheDocument()
    expect(screen.getByText('T1566')).toBeInTheDocument()
    expect(screen.getByText('LLM extraction was off (offline mode).')).toBeInTheDocument()
  })

  it('invites a first investigation when none has run', async () => {
    stubApi({
      ...caseRoutes,
      [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([]),
    })

    renderAt(`/cases/${CASE.id}`)

    expect(await screen.findByRole('heading', { name: 'No investigation yet' })).toBeInTheDocument()
  })
})
