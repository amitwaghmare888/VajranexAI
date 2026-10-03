import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import type { WatchlistItem } from '@/features/watchlist'
import { demoAccount, problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

const ITEM: WatchlistItem = {
  id: 'w1',
  entity_key: 'Phone:+919876543210',
  entity_type: 'Phone',
  value: '+919876543210',
  label: '+91 98••• ••210',
  status: 'malicious',
  note: 'Fake HR recruiter',
  created_at: '2026-09-27T10:00:00Z',
  updated_at: '2026-09-27T10:00:00Z',
  added_by: 'Asha Rao',
  match_count: 5,
  last_match_at: '2026-09-29T09:00:00Z',
  recent_matches: [
    {
      case_id: 'case-1',
      reference: 'VX-2026-0142',
      title: 'Fake job offer',
      risk_level: 'CRITICAL',
      matched_at: '2026-09-29T09:00:00Z',
    },
    {
      case_id: 'case-2',
      reference: 'VX-2026-0128',
      title: 'Part-time task scam',
      risk_level: 'HIGH',
      matched_at: '2026-09-28T09:00:00Z',
    },
  ],
}

const NOTIFICATIONS = {
  unread: 1,
  items: [
    {
      id: 'n1',
      kind: 'watchlist_match',
      title: 'Watchlist match: Phone +91 98••• ••210 (malicious)',
      body: 'VX-2026-0150 · Loan app harassment',
      link: '/cases/case-3',
      created_at: '2026-09-29T09:00:00Z',
      read: false,
    },
    {
      id: 'n0',
      kind: 'watchlist_match',
      title: 'Watchlist match: Domain technova-careers[.]in (malicious)',
      body: 'VX-2026-0142 · Fake job offer',
      link: '/cases/case-1',
      created_at: '2026-09-28T09:00:00Z',
      read: true,
    },
  ],
}

function renderAt(
  path: string,
  handlers: Parameters<typeof stubApi>[0] = {},
  role = demoAccount.role,
) {
  const api = stubApi({
    'GET /api/v1/auth/session': sessionOf({ ...demoAccount, role }),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
    'GET /api/v1/watchlist': () =>
      Response.json({ items: [ITEM], matches_this_week: 7, cases_flagged: 4 }),
    'GET /api/v1/notifications': () => Response.json(NOTIFICATIONS),
    ...handlers,
  })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return { api, router }
}

describe('Watchlist', () => {
  it('shows stats, entries and recent matches, and filters by status', async () => {
    const { api } = renderAt('/watchlist')
    const user = userEvent.setup()

    expect(await screen.findByText('Fake HR recruiter')).toBeInTheDocument()
    expect(screen.getByText('Matches this week').closest('div')?.parentElement).toHaveTextContent(
      '7',
    )
    expect(screen.getByRole('link', { name: '+91 98••• ••210' })).toHaveAttribute(
      'href',
      '/entities/Phone%3A%2B919876543210',
    )
    expect(screen.getByText('Malicious', { selector: 'span' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Show recent matches of +91 98••• ••210' }))
    const matches = screen.getByRole('region', { name: 'Recent matches of +91 98••• ••210' })
    expect(within(matches).getByRole('link', { name: /Part-time task scam/ })).toHaveAttribute(
      'href',
      '/cases/case-2',
    )
    expect(within(matches).getByRole('link', { name: /View all 5 matches/ })).toBeInTheDocument()

    await user.selectOptions(screen.getByRole('combobox', { name: 'Status' }), 'suspicious')
    expect(api.requests.some((r) => r.url.includes('status=suspicious'))).toBe(true)
  })

  it('adds an identifier and shows a duplicate as a field error', async () => {
    let posted: unknown
    renderAt('/watchlist', {
      'POST /api/v1/watchlist': async (request) => {
        posted = await request.json()
        return problem(409, 'conflict', 'This identifier is already on the watchlist')
      },
    })
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Add identifier' }))
    const dialog = screen.getByRole('dialog', { name: 'Add to watchlist' })
    await user.selectOptions(within(dialog).getByLabelText('Type'), 'Domain')
    await user.type(within(dialog).getByLabelText('Identifier'), 'technova-careers.in')
    await user.click(within(dialog).getByRole('radio', { name: 'Suspicious' }))
    await user.type(within(dialog).getByLabelText('Note'), 'Offer page')
    await user.click(within(dialog).getByRole('button', { name: 'Add to watchlist' }))

    expect(
      await within(dialog).findByText('This identifier is already on the watchlist'),
    ).toBeInTheDocument()
    expect(posted).toEqual({
      type: 'Domain',
      value: 'technova-careers.in',
      status: 'suspicious',
      note: 'Offer page',
    })
  })

  it('asks for confirmation before removing an entry (QA-10)', async () => {
    let deletes = 0
    renderAt('/watchlist', {
      'DELETE /api/v1/watchlist/w1': () => {
        deletes += 1
        return new Response(null, { status: 204 })
      },
    })
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Edit +91 98••• ••210' }))
    const dialog = screen.getByRole('dialog', { name: 'Edit watchlist entry' })
    await user.click(within(dialog).getByRole('button', { name: 'Remove from watchlist' }))
    expect(deletes).toBe(0)
    expect(within(dialog).getByText(/New cases containing it will no longer be flagged/))

    await user.click(within(dialog).getByRole('button', { name: 'Confirm removal' }))
    await screen.findByText('Removed from the watchlist')
    expect(deletes).toBe(1)
  })

  it('is read-only for viewers', async () => {
    renderAt('/watchlist', {}, 'viewer')

    expect(await screen.findByText('Fake HR recruiter')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add identifier' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Edit / })).not.toBeInTheDocument()
  })
})

describe('Notifications bell', () => {
  it('shows the unread count and opens a notification, marking it read', async () => {
    let marked = ''
    const { router } = renderAt('/dashboard', {
      'GET /api/v1/dashboard/summary': () => problem(500, 'internal_error', 'not needed here'),
      'POST /api/v1/notifications/n1/read': (request) => {
        marked = new URL(request.url).pathname
        return new Response(null, { status: 204 })
      },
    })
    const user = userEvent.setup()

    const bell = await screen.findByRole('button', { name: 'Notifications, 1 unread' })
    await user.click(bell)
    const unread = await screen.findByRole('menuitem', { name: /Loan app harassment/ })
    expect(unread).toHaveTextContent(', unread')
    expect(screen.getByRole('menuitem', { name: /Fake job offer/ })).toHaveTextContent(', read')

    await user.click(unread)

    expect(marked).toBe('/api/v1/notifications/n1/read')
    expect(router.state.location.pathname).toBe('/cases/case-3')
  })
})
