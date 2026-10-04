import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import type { components } from '@/shared/api/schema'
import { demoAccount, problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Schemas = components['schemas']

function source(overrides: Partial<Schemas['ThreatIntelSourceOut']>) {
  return {
    source: 'virustotal',
    label: 'VirusTotal',
    configured: true,
    mode: 'live',
    circuit: 'closed',
    used: 42,
    budget: 500,
    budget_period: 'day',
    over_budget: false,
    cache_hits: 7,
    failures: 0,
    ...overrides,
  } satisfies Schemas['ThreatIntelSourceOut']
}

function integrations(offline = false): Schemas['IntegrationsOut'] {
  return {
    offline_mode: offline,
    threat_intel: [
      source({}),
      source({ source: 'safe_browsing', label: 'Google Safe Browsing', circuit: 'open' }),
      source({ source: 'abuseipdb', label: 'AbuseIPDB', used: 900, budget: 1000 }),
      source({ source: 'ipqs_url', label: 'IPQualityScore URL', configured: false }),
      source({ source: 'urlhaus', label: 'URLhaus', over_budget: true, budget_period: 'month' }),
    ],
    ai_gateway: { status: 'ok', detail: null },
    ai_gateway_endpoint: 'localhost:20128',
    decision_model: { status: 'ok', detail: 'Keyword rules; no model to load' },
    decision_backend_configured: 'rules',
    decision_backend_active: 'rules',
  }
}

function renderAt(path: string, role: 'admin' | 'investigator' = 'investigator', fail = false) {
  let offline = false
  const { requests } = stubApi({
    'GET /api/v1/auth/session': sessionOf({ ...demoAccount, role }),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
    'GET /api/v1/workspace/integrations': () =>
      fail ? problem(500, 'internal', 'Boom') : Response.json(integrations(offline)),
    'PUT /api/v1/workspace/offline-mode': async (request) => {
      offline = ((await request.json()) as { enabled: boolean }).enabled
      return Response.json({ offline_mode: offline })
    },
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </AppProviders>,
  )
  return requests
}

describe('Settings integrations and usage', () => {
  it('shows each source with its status and usage, and never a key', async () => {
    renderAt('/settings?section=integrations')

    const list = within(await screen.findByRole('list', { name: 'Threat intelligence sources' }))
    const row = (label: string) => within(list.getByText(label).closest('li') as HTMLElement)
    expect(row('VirusTotal').getByText('Ready')).toBeInTheDocument()
    expect(row('VirusTotal').getByText('42 of 500 today')).toBeInTheDocument()
    expect(row('Google Safe Browsing').getByText('Paused after failures')).toBeInTheDocument()
    expect(row('IPQualityScore URL').getByText('Not configured')).toBeInTheDocument()
    expect(row('URLhaus').getByText('Over budget')).toBeInTheDocument()
    expect(row('URLhaus').getByText('42 of 500 this month')).toBeInTheDocument()
    expect(screen.getByText('localhost:20128')).toBeInTheDocument()
    expect(screen.getByText('Rules backend')).toBeInTheDocument()
    // The rules backend answers every investigation: active, never "Off" (QA-11).
    const decision = within(screen.getByRole('region', { name: 'Decision model' }))
    expect(decision.getByText('Active')).toBeInTheDocument()
    expect(screen.getByText(/never shown here/)).toBeInTheDocument()
  })

  it('lets an admin turn offline mode on', async () => {
    const requests = renderAt('/settings?section=offline', 'admin')
    const user = userEvent.setup()

    const toggle = await screen.findByRole('switch', { name: 'Offline mode' })
    expect(toggle).toHaveAttribute('aria-checked', 'false')
    await user.click(toggle)

    expect(await screen.findByRole('switch', { name: 'Offline mode' })).toHaveAttribute(
      'aria-checked',
      'true',
    )
    const put = requests.find((r) => r.method === 'PUT')
    expect(put?.headers.get('X-CSRF-Token')).toBe('tok')
  })

  it('shows the switch read-only to other roles', async () => {
    renderAt('/settings?section=offline')

    expect(await screen.findByRole('switch', { name: 'Offline mode' })).toBeDisabled()
    expect(screen.getByText('Only admins can change this.')).toBeInTheDocument()
  })

  it('lists usage against each budget with cache hits and failures', async () => {
    renderAt('/settings?section=usage')

    const table = within(await screen.findByRole('table'))
    const abuse = within(
      table.getByRole('rowheader', { name: 'AbuseIPDB' }).closest('tr') as HTMLElement,
    )
    expect(abuse.getByText('900 of 1,000 today')).toBeInTheDocument()
    expect(table.getAllByText('7')).toHaveLength(5)
  })

  it('offers a retry when the status cannot be loaded', async () => {
    renderAt('/settings?section=integrations', 'investigator', true)

    expect(
      await screen.findByText('The integration status could not be loaded.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
