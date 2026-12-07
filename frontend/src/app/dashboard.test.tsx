import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { components } from '@/shared/api/schema'
import { problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Summary = components['schemas']['DashboardSummaryOut']

const ZERO = { value: 0, previous: 0, delta: 0, series: [0, 0, 0] }

function kpi(previous: number, value: number) {
  return { value, previous, delta: value - previous, series: [previous, value - 1, value] }
}

const EMPTY: Summary = {
  period: 'all',
  period_days: 30,
  generated_at: '2026-09-27T12:00:00Z',
  open_cases: ZERO,
  high_risk_cases: ZERO,
  confirmed_claims: ZERO,
  cross_case_links: ZERO,
  total_cases: 0,
  cases_per_stage: {},
  reused_identifiers: [],
  recent_cases: [],
  running: [],
}

const SUMMARY: Summary = {
  ...EMPTY,
  open_cases: kpi(18, 24),
  high_risk_cases: kpi(6, 9),
  confirmed_claims: kpi(45, 57),
  cross_case_links: { value: 14, previous: 14, delta: 0, series: [14, 14, 14] },
  total_cases: 24,
  cases_per_stage: {
    S2_SOCIAL_ENGINEERING: 7,
    S6_ACCOUNT_TAKEOVER: 16,
    S7_FINANCIAL_EXPLOITATION: 5,
  },
  reused_identifiers: [
    {
      key: 'Phone:+919876543210',
      type: 'Phone',
      safe_value: '+91 98••• ••210',
      value: '+91 98765 43210',
      case_count: 5,
    },
  ],
  recent_cases: [
    {
      id: 'case-1',
      reference: 'VX-2026-0142',
      title: 'Fake job offer via WhatsApp',
      risk_level: 'CRITICAL',
      current_stage: 'S6_ACCOUNT_TAKEOVER',
      evidence_count: 7,
      last_activity: new Date(Date.now() - 12 * 60_000).toISOString(),
    },
  ],
  running: [
    {
      run_id: 'run-9',
      case_id: 'case-1',
      reference: 'VX-2026-0142',
      title: 'Fake job offer via WhatsApp',
      status: 'running',
      current_node: 'kg_write',
      started_at: '2026-09-27T11:59:00Z',
    },
  ],
}

function renderDashboard(summary: () => Response, path = '/dashboard') {
  const { requests } = stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/dashboard/summary': summary,
  })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  const ranges = () =>
    requests
      .filter((r) => r.url.includes('/dashboard/summary'))
      .map((r) => new URL(r.url).searchParams.get('range'))
  return { router, ranges }
}

describe('Dashboard', () => {
  it('shows KPI cards with contextual tabular-nums micro-metrics', async () => {
    renderDashboard(() => Response.json(SUMMARY))

    const open = await screen.findByRole('region', { name: 'Open Cases' })
    expect(await within(open).findByText('Across 3 active kill chain stages')).toBeInTheDocument()
    expect(open).toHaveTextContent('24')

    const highRisk = screen.getByRole('region', { name: 'High Risk Cases' })
    expect(highRisk).toHaveTextContent('9')
    expect(within(highRisk).getByText('38% of open investigation queue')).toHaveClass(
      'text-amber-400/90',
    )

    const confirmed = screen.getByRole('region', { name: 'Confirmed Claims' })
    expect(confirmed).toHaveTextContent('57')
    expect(within(confirmed).getByText('2.4 verified claims per case')).toHaveClass(
      'text-emerald-400/85',
    )

    const links = screen.getByRole('region', { name: 'Linked Cases' })
    expect(links).toHaveTextContent('14')
    expect(within(links).getByText('Sharing 1 repeat identifiers')).toBeInTheDocument()
  })

  it('draws stage bars to scale, highlights the busiest and links each to its cases', async () => {
    renderDashboard(() => Response.json(SUMMARY))

    const busiest = await screen.findByRole('link', {
      name: 'S6 Account takeover: 16 cases, 57% of cases. Show these cases',
    })
    expect(busiest).toHaveAttribute('href', '/cases?stage=S6_ACCOUNT_TAKEOVER')
    const heights = screen.getAllByTestId('stage-bar').map((bar) => bar.style.height)
    // 88px is the tallest bar; empty stages keep a 2px stub.
    expect(heights).toEqual(['2px', '39px', '2px', '2px', '2px', '88px', '28px', '2px'])
    expect(screen.getByText('Most cases are at', { exact: false })).toHaveTextContent(
      'S6 Account takeover',
    )
  })

  it('lists reused identifiers with copy and a link to their cases', async () => {
    const user = userEvent.setup()
    renderDashboard(() => Response.json(SUMMARY))

    expect(await screen.findByText('+91 98••• ••210')).toBeInTheDocument()
    expect(screen.getByText('1 shared')).toBeInTheDocument()
    expect(screen.getByText('PHONE')).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'View the profile of Phone +91 98••• ••210' }),
    ).toHaveAttribute('href', '/entities/Phone%3A%2B919876543210')
    await user.click(screen.getByRole('button', { name: 'Copy Phone' }))
    expect(await navigator.clipboard.readText()).toBe('+91 98765 43210')
    expect(await screen.findByText('Copied')).toBeInTheDocument()

    const recent = within(screen.getByRole('region', { name: 'Recent cases' }))
    expect(recent.getByText('VX-2026-0142')).toBeInTheDocument()
    expect(recent.getByText('12 minutes ago')).toBeInTheDocument()
    expect(recent.getByText('7 items')).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Progress of VX-2026-0142' })).toHaveAttribute(
      'aria-valuenow',
      '29',
    )
    expect(screen.getByRole('link', { name: 'New Case' })).toHaveAttribute('href', '/cases/new')
  })

  it('defaults to All Time and refetches when selecting a finite window', async () => {
    const user = userEvent.setup()
    const { router, ranges } = renderDashboard(() => Response.json(SUMMARY))

    const picker = await screen.findByRole('button', { name: 'Date range: All Time' })
    expect(picker).toHaveTextContent('All time')
    await user.click(picker)
    await user.click(await screen.findByRole('menuitemradio', { name: 'Last 7 Days' }))

    expect(router.state.location.search).toBe('?range=7d')
    expect(
      await screen.findByText('Fraud activity across your workspace for the last 7 days.'),
    ).toBeInTheDocument()
    await vi.waitFor(() => {
      expect(ranges()).toContain('7d')
    })
    expect(ranges()[0]).toBe('all')
  })

  it('is honest when there is no data yet', async () => {
    renderDashboard(() => Response.json(EMPTY))

    expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Open Cases' })).toHaveTextContent('No cases yet')
    expect(screen.getByRole('link', { name: 'Create a case' })).toHaveAttribute(
      'href',
      '/cases/new',
    )
  })

  it('shows an error with a retry', async () => {
    renderDashboard(() => problem(500, 'internal_error', 'Boom'))

    expect(await screen.findByText('The dashboard could not be loaded.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
