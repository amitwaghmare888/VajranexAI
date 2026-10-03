import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'

import { primaryNavigation } from '@/shared/config/navigation'
import { problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from '../providers'
import { createQueryClient } from '../query-client'
import { routes } from '../routes'

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return router
}

afterEach(() => {
  window.localStorage.clear()
})

const signedIn = () =>
  stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
  })

describe('AppShell', () => {
  it('renders every primary navigation link and the active page empty state', async () => {
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/cases': () => Response.json({ items: [], next_cursor: null }),
    })

    renderAt('/cases')

    const nav = within(await screen.findByRole('navigation', { name: 'Primary' }))
    for (const item of primaryNavigation) {
      expect(nav.getByRole('link', { name: item.title })).toHaveAttribute('href', item.path)
    }
    expect(nav.getByRole('link', { name: 'Cases' })).toHaveAttribute('aria-current', 'page')
    expect(await screen.findByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
    expect(await screen.findByText('API online')).toBeInTheDocument()
    expect(document.title).toBe('Cases · VAJRANEX AI') // QA-19
  })

  it('shows the user menu with name, workspace and role, and signs out', async () => {
    const { requests } = stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/logout': () => new Response(null, { status: 204 }),
    })
    const router = renderAt('/dashboard')
    const user = userEvent.setup()

    const trigger = await screen.findByRole('button', { name: 'Account menu for Asha Rao' })
    expect(trigger).toHaveTextContent('Asha RaoInvestigator')
    await user.click(trigger)
    await user.click(await screen.findByRole('menuitem', { name: 'Sign out' }))

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/sign-in')
    const logout = requests.find((r) => new URL(r.url).pathname === '/api/v1/auth/logout')
    expect(logout?.headers.get('X-CSRF-Token')).toBe('tok')
  })

  it('collapses the sidebar to the icon rail and remembers the choice', async () => {
    signedIn()
    const user = userEvent.setup()
    const first = renderAt('/dashboard')

    await user.click(await screen.findByRole('button', { name: 'Toggle sidebar' }))

    expect(document.querySelector('[data-slot="sidebar"]')).toHaveAttribute(
      'data-state',
      'collapsed',
    )
    expect(window.localStorage.getItem('vajranex-sidebar-open')).toBe('false')
    first.dispose()

    renderAt('/dashboard')
    await screen.findByRole('navigation', { name: 'Primary' })
    expect([...document.querySelectorAll('[data-slot="sidebar"]')].at(-1)).toHaveAttribute(
      'data-state',
      'collapsed',
    )
  })

  it('opens the command palette from the search field with every destination', async () => {
    signedIn()
    const user = userEvent.setup()
    renderAt('/dashboard')

    await user.click(await screen.findByRole('button', { name: 'Search cases and pages (Ctrl K)' }))

    const palette = within(await screen.findByRole('dialog'))
    for (const item of primaryNavigation) {
      expect(palette.getByRole('option', { name: item.title })).toBeInTheDocument()
    }
    expect(palette.getByRole('option', { name: /Toggle sidebar/ })).toBeInTheDocument()
  })

  it('finds a case by its title in the command palette and opens it (QA-12)', async () => {
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/cases': () =>
        Response.json({
          items: [{ id: 'case-7', reference: 'VX-2026-0007', title: 'TechNova joining fee' }],
          next_cursor: null,
        }),
    })
    const user = userEvent.setup()
    const router = renderAt('/dashboard')

    await user.click(await screen.findByRole('button', { name: 'Search cases and pages (Ctrl K)' }))
    await user.type(await screen.findByRole('combobox'), 'technova')
    await user.click(await screen.findByRole('option', { name: /TechNova joining fee/ }))

    expect(router.state.location.pathname).toBe('/cases/case-7')
  })

  it('rechecks the API status as soon as a request fails (QA-23)', async () => {
    let apiUp = true
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () =>
        apiUp ? Response.json(readyBody) : problem(502, 'bad_gateway', 'Down'),
      'GET /api/v1/campaigns': () => problem(502, 'bad_gateway', 'Down'),
    })
    renderAt('/dashboard')
    expect(await screen.findByText('API online')).toBeInTheDocument()

    apiUp = false
    await userEvent.setup().click(screen.getByRole('link', { name: 'Campaigns' }))

    // Without waiting for the 30 s poll.
    expect(await screen.findByText(/API (offline|unreachable|degraded)/)).toBeInTheDocument()
  })

  it('routes to the Campaigns page', async () => {
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/campaigns': () => Response.json([]),
    })
    renderAt('/campaigns')

    expect(await screen.findByRole('heading', { level: 1, name: 'Campaigns' })).toBeInTheDocument()
    expect(
      await screen.findByRole('heading', { name: 'No campaigns detected yet' }),
    ).toBeInTheDocument()
  })
})
