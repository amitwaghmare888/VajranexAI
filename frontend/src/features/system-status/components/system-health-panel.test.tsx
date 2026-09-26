import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { readyBody, stubApi } from '@/test/fake-api'

import { SystemHealthPanel } from './system-health-panel'

function renderPanel() {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <SystemHealthPanel />
    </QueryClientProvider>,
  )
}

function row(label: string) {
  const item = screen.getByText(label).closest('li')
  if (!item) throw new Error(`no row for ${label}`)
  return within(item)
}

describe('SystemHealthPanel', () => {
  it('labels every check and shows offline optional dependencies as off', async () => {
    stubApi({ 'GET /health/ready': () => Response.json(readyBody) })

    renderPanel()

    expect(await screen.findByText('Provenance database')).toBeInTheDocument()
    expect(row('Provenance database').getByText('Operational')).toBeInTheDocument()
    expect(row('LLM gateway (OmniRoute)').getByText('Off')).toBeInTheDocument()
    expect(row('LLM gateway (OmniRoute)').getByText('Optional')).toBeInTheDocument()
    expect(
      row('Decision model').getByText('rules backend (no model configured)'),
    ).toBeInTheDocument()
  })

  it('shows unavailable and loaded dependencies with their detail', async () => {
    stubApi({
      'GET /health/ready': () =>
        Response.json({
          status: 'ready',
          checks: {
            database: { status: 'ok' },
            llm_gateway: { status: 'unavailable', detail: 'gateway timed out', optional: true },
            decision_model: {
              status: 'ok',
              detail: 'laya-multilingual @ e4e9ddf',
              optional: true,
            },
          },
        }),
    })

    renderPanel()

    const gateway = await screen.findByText('LLM gateway (OmniRoute)')
    expect(gateway).toBeInTheDocument()
    expect(row('LLM gateway (OmniRoute)').getByText('Unavailable')).toBeInTheDocument()
    expect(row('LLM gateway (OmniRoute)').getByText('gateway timed out')).toBeInTheDocument()
    expect(row('Decision model').getByText('Operational')).toBeInTheDocument()
    expect(row('Decision model').getByText('laya-multilingual @ e4e9ddf')).toBeInTheDocument()
  })

  it('shows a failing required check', async () => {
    stubApi({
      'GET /health/ready': () =>
        Response.json(
          { status: 'not_ready', checks: { database: { status: 'fail', detail: 'Locked' } } },
          { status: 503 },
        ),
    })

    renderPanel()

    expect(await screen.findByText('Failing')).toBeInTheDocument()
    expect(row('Provenance database').getByText('Locked')).toBeInTheDocument()
  })
})
