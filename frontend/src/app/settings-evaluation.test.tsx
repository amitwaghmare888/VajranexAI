import { render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import type { components } from '@/shared/api/schema'
import { demoAccount, problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Row = components['schemas']['EvaluationRowOut']

function row(key: string, name: string, f1: number | null, extra: Partial<Row> = {}): Row {
  return {
    key,
    name,
    precision: 0.9,
    recall: 0.8,
    f1,
    accuracy: 0.85,
    current_stage_accuracy: null,
    reached_macro_f1: null,
    next_top1: null,
    next_top2: null,
    confirmed_correct: null,
    uci_f1: null,
    ...extra,
  }
}

const RESULTS: components['schemas']['EvaluationOut'] = {
  split: 'test',
  seed: 20261024,
  messages: 61,
  scam: 40,
  genuine: 21,
  sequences: 16,
  prefixes: 70,
  uci_test_messages: 3344,
  headline: [
    row('A', 'A. Pattern rules only', 0.61),
    row('D', 'D. Full system', 0.84, { confirmed_correct: 1 }),
    row('keyword', 'Baseline: keyword filter', null, { recall: 0 }),
  ],
  risk: [{ label: 'scam', low: 3, medium: 5, high: 20, critical: 12 }],
  stages: [{ stage: 'S1_INITIAL_CONTACT', precision: 1, recall: 0.25, f1: 0.4, support: 30 }],
  next_stage: [{ name: 'D', top1: 0.3, top2: 0.55 }],
  campaigns: [{ variant: 'With label propagation', precision: 1, recall: 1 }],
  latency_median_s: 0.08,
  latency_p95_s: 0.15,
  notes: [],
}

function renderEvaluation(response: () => Response) {
  stubApi({
    'GET /api/v1/auth/session': sessionOf(demoAccount),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/evaluation': response,
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider
        router={createMemoryRouter(routes, { initialEntries: ['/settings?section=evaluation'] })}
      />
    </AppProviders>,
  )
}

describe('Settings evaluation', () => {
  it('shows the headline table, with n/a for undefined rates, and the charts', async () => {
    renderEvaluation(() => Response.json(RESULTS))

    const table = within(await screen.findByRole('table'))
    const full = within(
      table.getByRole('rowheader', { name: 'D. Full system' }).closest('tr') as HTMLElement,
    )
    expect(full.getByText('0.84')).toBeInTheDocument()
    expect(full.getByText('1.00')).toBeInTheDocument()
    const keyword = within(
      table
        .getByRole('rowheader', { name: 'Baseline: keyword filter' })
        .closest('tr') as HTMLElement,
    )
    expect(keyword.getAllByText('n/a').length).toBeGreaterThan(0)
    expect(screen.getByText(/61 synthetic messages \(40 scam, 21 genuine\)/)).toBeInTheDocument()
    expect(screen.getByText(/median 0.08 s, p95 0.15 s/)).toBeInTheDocument()
    expect(screen.getByText('Detection F1 by mode')).toBeInTheDocument()
    expect(screen.getByText('S1 INITIAL CONTACT')).toBeInTheDocument()
  })

  it('says how to create results when there are none', async () => {
    renderEvaluation(() => problem(404, 'not_found', 'No evaluation results yet.'))

    expect(await screen.findByText('No evaluation results yet')).toBeInTheDocument()
    expect(screen.getByText('just eval')).toBeInTheDocument()
  })

  it('offers a retry when the results cannot be loaded', async () => {
    renderEvaluation(() => problem(500, 'internal', 'Boom'))

    expect(
      await screen.findByText('The evaluation results could not be loaded.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
