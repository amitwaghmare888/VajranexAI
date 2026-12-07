import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import { readyBody, sessionOf, signedOutSession, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

function renderLanding() {
  const router = createMemoryRouter(routes, { initialEntries: ['/'] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return router
}

describe('Void-Emerald Landing page (/)', () => {
  it('renders the flagship showcase, interactive workspace module tiles, and auth links', async () => {
    stubApi({ 'GET /api/v1/auth/session': signedOutSession() })
    renderLanding()
    const user = userEvent.setup()

    expect(
      await screen.findByRole('heading', {
        name: /Trace the scam\.\s*Map the network\.\s*Stop the payout\./,
      }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sign In' })).toHaveAttribute('href', '/sign-in')
    expect(screen.getAllByRole('link', { name: 'Create Account' })[0]).toHaveAttribute(
      'href',
      '/sign-up',
    )
    expect(screen.getByText('hr.technova@okaxis')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Quick Check/ }))
    expect(screen.getByText('billdesk.verify@ybl')).toBeInTheDocument()
    expect(screen.getByText('2026 VajraNex AI. All rights reserved.')).toBeInTheDocument()
  })

  it('offers instant workspace access when already authenticated', async () => {
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
    })
    renderLanding()

    const openButtons = await screen.findAllByRole('link', { name: 'Open Workspace' })
    expect(openButtons[0]).toHaveAttribute('href', '/dashboard')
  })
})
