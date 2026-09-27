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

describe('placeholder pages', () => {
  it('dashboard shows empty KPI cards and the eight-stage chart without invented numbers', async () => {
    renderSignedIn('/dashboard')

    for (const label of ['Open cases', 'High-risk cases', 'Confirmed claims', 'Cross-case links']) {
      expect(await screen.findByRole('region', { name: label })).toHaveTextContent('—')
    }
    const stages = within(screen.getByRole('list', { name: 'Fraud lifecycle stages' }))
    expect(stages.getAllByRole('listitem')).toHaveLength(8)
    expect(stages.getByText('Takeover')).toBeInTheDocument()
    // Creating a case exists: the header action navigates, it is not a "coming soon" button.
    expect(screen.getByRole('link', { name: 'New case' })).toHaveAttribute('href', '/cases/new')
  })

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

  it('settings sections that are not built yet say so', async () => {
    renderSignedIn('/settings?section=usage')

    expect(
      await screen.findByRole('heading', { name: 'No usage recorded yet' }),
    ).toBeInTheDocument()
  })
})
