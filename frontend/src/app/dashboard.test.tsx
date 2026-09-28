import { render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import type { components } from '@/shared/api/schema'
import { problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Summary = components['schemas']['DashboardSummaryOut']

const EMPTY: Summary = {
  period_days: 30,
  generated_at: '2026-09-27T12:00:00Z',
  open_cases: { value: 0, previous: 0 },
  high_risk_cases: { value: 0, previous: 0 },
  confirmed_claims: { value: 0, previous: 0 },
  cross_case_links: { value: 0, previous: 0 },
  total_cases: 0,
  cases_per_stage: {},
  reused_identifiers: [],
  recent_cases: [],
  running: [],
}

const SUMMARY: Summary = {
  ...EMPTY,
  open_cases: { value: 24, previous: 18 },
  high_risk_cases: { value: 9, previous: 6 },
  confirmed_claims: { value: 57, previous: 45 },
  cross_case_links: { value: 14, previous: 14 },
  total_cases: 24,
  cases_per_stage: {
    S2_SOCIAL_ENGINEERING: 7,
    S6_ACCOUNT_TAKEOVER: 16,
    S7_FINANCIAL_EXPLOITATION: 5,
  },
  reused_identifiers: [
    { type: 'Phone', safe_value: '+91 98••• ••210', case_count: 5, case_ids: ['case-1', 'case-2'] },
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

function renderDashboard(summary: () => Response) {
  stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/dashboard/summary': summary,
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: ['/dashboard'] })} />
    </AppProviders>,
  )
}

describe('Dashboard', () => {
  it('shows KPIs with deltas coloured by meaning, stages, identifiers, cases and live runs', async () => {
    renderDashboard(() => Response.json(SUMMARY))

    await screen.findByText('+3 vs 30 days ago')
    const highRisk = screen.getByRole('region', { name: 'High-risk cases' })
    expect(highRisk).toHaveTextContent('9')
    expect(within(highRisk).getByText('+3 vs 30 days ago')).toHaveClass('text-severity-high')
    expect(
      within(screen.getByRole('region', { name: 'Confirmed claims' })).getByText(
        '+12 vs 30 days ago',
      ),
    ).toHaveClass('text-severity-confirmed')
    expect(screen.getByText('No change in 30 days')).toBeInTheDocument()

    expect(screen.getByText('Most cases are at', { exact: false })).toHaveTextContent(
      'S6 Account takeover',
    )
    expect(screen.getByText('+91 98••• ••210')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /View the latest case/ })).toHaveAttribute(
      'href',
      '/cases/case-1',
    )
    const recent = within(screen.getByRole('region', { name: 'Recent cases' }))
    expect(recent.getByText('VX-2026-0142')).toBeInTheDocument()
    expect(recent.getByText('12 minutes ago')).toBeInTheDocument()
    expect(recent.getByText('7 items')).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Progress of VX-2026-0142' })).toHaveAttribute(
      'aria-valuenow',
      '29',
    )
    expect(screen.getByRole('link', { name: 'New case' })).toHaveAttribute('href', '/cases/new')
  })

  it('is honest when there is no data yet', async () => {
    renderDashboard(() => Response.json(EMPTY))

    expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
    expect(screen.queryByText(/vs 30 days ago/)).not.toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Open cases' })).toHaveTextContent('No cases yet')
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
