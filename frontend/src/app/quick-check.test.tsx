import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import type { QuickCheckResult } from '@/features/quick-check'
import { demoAccount, problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

const MESSAGE = 'Registration fee Rs 1,999 turant bhejo UPI hr.technova@okaxis pe'

const RESULT: QuickCheckResult = {
  checked_at: '2026-10-25T10:00:00Z',
  input_kind: 'text',
  risk_level: 'HIGH',
  risk_rationale: ['Inferred: Message requests a payment or fee (confidence 0.90)'],
  current_stage: {
    id: 'S7_FINANCIAL_EXPLOITATION',
    name: 'Financial exploitation',
    confidence: 0.9,
    artifact_ids: [],
    reached: true,
    reasons: [],
  },
  predicted_next: [
    { id: 'S8_MONEY_MOVEMENT', name: 'Money movement', probability: 0.52, because: ['Fee paid'] },
    {
      id: 'S6_ACCOUNT_TAKEOVER',
      name: 'Account takeover',
      probability: 0.21,
      because: ['Prior'],
    },
  ],
  claims: [
    {
      statement: 'Message requests a payment or fee',
      status: 'INFERRED',
      severity: 'HIGH',
      confidence: 0.9,
      stage: 'S7_FINANCIAL_EXPLOITATION',
      independent_sources: 1,
      support: [{ tool: 'scam_patterns', family: 'lexical', excerpt: 'Registration fee' }],
    },
  ],
  identifiers: [
    { type: 'Phone', safe_value: '+91 98••• ••210', threat_intel: {}, other_case_count: 2 },
    { type: 'Account', safe_value: 'hr.technova@okaxis', threat_intel: {}, other_case_count: 0 },
  ],
  watchlist_matches: [{ type: 'Account', safe_value: 'hr.technova@okaxis', status: 'malicious' }],
  recommended_actions: ['Do not pay any fee.'],
  limitations: ['Offline mode was on for this workspace.'],
}

function renderPage(
  check: (request: Request) => Response | Promise<Response>,
  role: 'investigator' | 'viewer' = 'investigator',
) {
  const api = stubApi({
    'GET /api/v1/auth/session': sessionOf({ ...demoAccount, role }),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
    'POST /api/v1/quick-check': check,
    'POST /api/v1/cases': () =>
      Response.json({ id: 'case-9', reference: 'VX-2026-0009', title: 't' }, { status: 201 }),
    'POST /api/v1/cases/case-9/evidence': () => Response.json({ id: 'e1' }, { status: 201 }),
    'POST /api/v1/cases/case-9/evidence/urls': () => Response.json([{ id: 'e1' }], { status: 201 }),
    'POST /api/v1/cases/case-9/investigations': () =>
      Response.json({ id: 'run-9', status: 'queued' }, { status: 201 }),
  })
  const router = createMemoryRouter(routes, { initialEntries: ['/quick-check'] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return { ...api, router }
}

async function checkText(text: string) {
  const user = userEvent.setup()
  const box = await screen.findByLabelText('Message or link')
  await user.click(box)
  await user.paste(text)
  await user.click(screen.getByRole('button', { name: 'Check' }))
  return user
}

describe('Quick Check', () => {
  it('starts empty, offers examples and rates a message in plain language', async () => {
    const { requests } = renderPage(() => Response.json(RESULT))
    const user = userEvent.setup()

    expect(await screen.findByText(/The answer appears here in seconds/)).toBeInTheDocument()
    expect(screen.queryByText(/not available yet/i)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Check' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Suspicious link' }))
    expect(screen.getByLabelText('Message or link')).toHaveValue('hxxp://sbi-kyc-update[.]in/login')
    await user.clear(screen.getByLabelText('Message or link'))
    await checkText(MESSAGE)

    const verdict = await screen.findByRole('region', { name: 'Verdict' })
    expect(within(verdict).getByText('Likely a scam')).toBeInTheDocument()
    const body = (await requests.find((r) => r.url.endsWith('/quick-check'))?.json()) as {
      text: string
    }
    expect(body).toEqual({ text: MESSAGE })
    const why = screen.getByRole('region', { name: 'Why' })
    expect(within(why).getByText('Message requests a payment or fee')).toBeInTheDocument()
    expect(within(why).getByText('“Registration fee”')).toBeInTheDocument()
    expect(within(why).getByText(/1 independent source/)).toBeInTheDocument()
    const stage = screen.getByRole('region', { name: 'Where this is in the fraud lifecycle' })
    expect(within(stage).getAllByText(/S7|S8|S6/)).toHaveLength(3)
    expect(screen.getByText('+91 98••• ••210')).toBeInTheDocument()
    expect(screen.getByText('in 2 other cases')).toBeInTheDocument()
    const alert = screen.getByRole('alert')
    expect(within(alert).getByText('On your workspace watchlist')).toBeInTheDocument()
    expect(within(alert).getByText('marked malicious')).toBeInTheDocument()
    expect(screen.getByText('Do not pay any fee.')).toBeInTheDocument()
    expect(screen.getByText('Offline mode was on for this workspace.')).toBeInTheDocument()
  })

  it('opens the checked message as a case and goes there', async () => {
    const { requests, router } = renderPage(() => Response.json(RESULT))
    const user = await checkText(MESSAGE)

    await user.click(await screen.findByRole('button', { name: 'Open as a case' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/cases/case-9')
    })
    const evidence = requests.find((r) => r.url.endsWith('/cases/case-9/evidence'))
    expect(await evidence?.json()).toMatchObject({ text: MESSAGE, kind: 'text' })
    expect(requests.some((r) => r.url.endsWith('/case-9/investigations'))).toBe(true)
  })

  it('opens a checked link as a URL item', async () => {
    const { requests, router } = renderPage(() => Response.json({ ...RESULT, input_kind: 'url' }))
    const user = await checkText('hxxp://sbi-kyc-update[.]in/login')

    await user.click(await screen.findByRole('button', { name: 'Open as a case' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/cases/case-9')
    })
    const urls = requests.find((r) => r.url.endsWith('/evidence/urls'))
    expect(await urls?.json()).toEqual({ urls: ['hxxp://sbi-kyc-update[.]in/login'] })
  })

  it('lets a viewer check but not open a case', async () => {
    renderPage(() => Response.json(RESULT), 'viewer')
    await checkText(MESSAGE)

    expect(await screen.findByRole('region', { name: 'Verdict' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Open as a case' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Check another' })).toBeInTheDocument()
  })

  it('says clearly when the per-user limit is reached', async () => {
    renderPage(() =>
      problem(429, 'rate_limited', 'Too many Quick Checks. Try again in 42 seconds.'),
    )
    await checkText(MESSAGE)

    const alert = await screen.findByRole('alert')
    expect(within(alert).getByText('Quick Check limit reached')).toBeInTheDocument()
    expect(within(alert).getByText(/Try again in 42 seconds/)).toBeInTheDocument()
  })

  it('shows an error with a retry that checks the same text again', async () => {
    let calls = 0
    const { requests } = renderPage(() => {
      calls += 1
      return calls === 1
        ? problem(503, 'unavailable', 'The check took too long.')
        : Response.json(RESULT)
    })
    const user = await checkText(MESSAGE)

    expect(await screen.findByText('The check could not be completed.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('region', { name: 'Verdict' })).toBeInTheDocument()
    expect(requests.filter((r) => r.url.endsWith('/quick-check'))).toHaveLength(2)
  })

  it('refuses text over the limit before sending it', async () => {
    const { requests } = renderPage(() => Response.json(RESULT))
    const user = userEvent.setup()
    await user.click(await screen.findByLabelText('Message or link'))
    await user.paste('a'.repeat(4001))

    expect(screen.getByText(/too long for a Quick Check/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Check' })).toBeDisabled()
    expect(requests.some((r) => r.url.endsWith('/quick-check'))).toBe(false)
  })
})
