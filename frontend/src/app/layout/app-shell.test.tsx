import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import { primaryNavigation } from '@/shared/config/navigation'
import { demoAccount, readyBody, stubApi } from '@/test/fake-api'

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

describe('AppShell', () => {
  it('renders every primary navigation link and the active page empty state', async () => {
    stubApi({
      'GET /api/v1/auth/me': () => Response.json(demoAccount),
      'GET /health/ready': () => Response.json(readyBody),
    })

    renderAt('/cases')

    const nav = within(await screen.findByRole('navigation', { name: 'Primary' }))
    for (const item of primaryNavigation) {
      expect(nav.getByRole('link', { name: item.title })).toHaveAttribute('href', item.path)
    }
    expect(nav.getByRole('link', { name: 'Cases' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
    expect(await screen.findByText('API online')).toBeInTheDocument()
  })

  it('shows the user menu with name, workspace and role, and signs out', async () => {
    const { requests } = stubApi({
      'GET /api/v1/auth/me': () => Response.json(demoAccount),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/logout': () => new Response(null, { status: 204 }),
    })
    const router = renderAt('/dashboard')
    const user = userEvent.setup()

    const trigger = await screen.findByRole('button', { name: 'Account menu for Asha Rao' })
    expect(trigger).toHaveTextContent('Asha RaoInvestigatorCyber Cell Navi Mumbai')
    await user.click(trigger)
    await user.click(await screen.findByRole('menuitem', { name: 'Sign out' }))

    expect(await screen.findByRole('heading', { name: 'Sign in to VAJRANEX' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/sign-in')
    const logout = requests.find((r) => new URL(r.url).pathname === '/api/v1/auth/logout')
    expect(logout?.headers.get('X-CSRF-Token')).toBe('tok')
  })
})
