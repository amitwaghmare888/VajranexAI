import { render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import { readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

function renderSignedIn(path: string) {
  stubApi({
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </AppProviders>,
  )
}

describe('settings and former placeholder pages', () => {
  it('settings opens on system health and deep-links to a section', async () => {
    renderSignedIn('/settings')

    expect(await screen.findByRole('heading', { name: 'System health' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'System health' })).toHaveAttribute(
      'aria-current',
      'page',
    )
  })

  it('settings profile shows the signed-in account', async () => {
    renderSignedIn('/settings?section=profile')

    const profile = within(await screen.findByRole('region', { name: 'Profile' }))
    expect(await profile.findByText('asha@example.com')).toHaveClass('font-mono')
    expect(profile.getByText('Investigator')).toBeInTheDocument()
    expect(profile.getByText('Cyber Cell Navi Mumbai')).toBeInTheDocument()
  })

  // The pages that were placeholders until the final features: none says it is unavailable.
  it.each([
    ['/quick-check', 'Quick Check'],
    ['/settings?section=workspace', 'Members'],
    ['/settings?section=security', 'Password'],
  ])('%s is built', async (path, heading) => {
    renderSignedIn(path)

    expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument()
    expect(screen.queryByText(/not available yet/i)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /coming|available in/i })).not.toBeInTheDocument()
  })

  it('no page or component says "not available yet"', () => {
    const sources = import.meta.glob<string>(['/src/**/*.tsx', '!/src/**/*.test.tsx'], {
      query: '?raw',
      import: 'default',
      eager: true,
    })
    expect(Object.keys(sources).length).toBeGreaterThan(50)
    const offenders = Object.entries(sources)
      .filter(([, text]) => /not available yet/i.test(text))
      .map(([file]) => file)
    expect(offenders).toEqual([])
  })
})
