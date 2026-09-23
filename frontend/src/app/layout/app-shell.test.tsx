import { render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { primaryNavigation } from '@/shared/config/navigation'

import { AppProviders } from '../providers'
import { createQueryClient } from '../query-client'
import { routes } from '../routes'

describe('AppShell', () => {
  it('renders every primary navigation link and the active page empty state', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(Response.json({ status: 'ready', checks: { database: { status: 'ok' } } })),
      ),
    )
    const router = createMemoryRouter(routes, { initialEntries: ['/cases'] })

    render(
      <AppProviders queryClient={createQueryClient()}>
        <RouterProvider router={router} />
      </AppProviders>,
    )

    const nav = within(screen.getByRole('navigation', { name: 'Primary' }))
    for (const item of primaryNavigation) {
      expect(nav.getByRole('link', { name: item.title })).toHaveAttribute('href', item.path)
    }
    expect(nav.getByRole('link', { name: 'Cases' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { name: 'No cases yet' })).toBeInTheDocument()
    expect(await screen.findByText('API online')).toBeInTheDocument()
  })
})
