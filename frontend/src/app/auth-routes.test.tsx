import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import {
  demoAccount,
  problem,
  readyBody,
  sessionOf,
  signedOutSession,
  stubApi,
} from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return router
}

const signedOut = signedOutSession()

describe('auth routes', () => {
  it('redirects a signed-out visitor to sign in, then back to the original page', async () => {
    let signedIn = false
    const { requests } = stubApi({
      'GET /api/v1/auth/session': () => (signedIn ? sessionOf()() : signedOut()),
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/login': () => {
        signedIn = true
        return Response.json(demoAccount)
      },
      'GET /health/ready': () => Response.json(readyBody),
    })
    const router = renderAt('/watchlist?filter=upi')
    const user = userEvent.setup()

    await screen.findByRole('heading', { name: 'Login' })
    // Signed out: no refresh attempt and no failing request (clean console).
    expect(requests.some((r) => r.url.endsWith('/auth/refresh'))).toBe(false)
    expect(router.state.location.pathname).toBe('/sign-in')
    expect(router.state.location.search).toBe('?next=%2Fwatchlist%3Ffilter%3Dupi')

    await user.type(screen.getByLabelText('Email'), 'asha@example.com')
    await user.type(screen.getByLabelText('Password'), 'correct horse battery')
    await user.click(screen.getByRole('button', { name: 'Login' }))

    await screen.findByRole('button', { name: 'Account menu for Asha Rao' })
    expect(router.state.location.pathname).toBe('/watchlist')
    expect(router.state.location.search).toBe('?filter=upi')
  })

  it('renders the prism glass login card with back-to-landing link, demo fill, and clean keyboard focus', async () => {
    stubApi({ 'GET /api/v1/auth/session': signedOut })
    renderAt('/sign-in')
    const user = userEvent.setup()

    expect(await screen.findByRole('heading', { name: 'Login' })).toBeInTheDocument()
    expect(screen.getByText('Welcome back to VajraNex')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to VajraNex' })).toHaveAttribute('href', '/')

    const email = screen.getByLabelText('Email')
    await waitFor(() => {
      expect(email).toHaveFocus()
    })
    const order = [
      screen.getByLabelText('Password'),
      screen.getByRole('button', { name: 'Show password' }),
      screen.getByRole('checkbox', { name: 'Remember me' }),
      screen.getByRole('button', { name: 'Demo credentials' }),
      screen.getByRole('button', { name: 'Login' }),
      screen.getByRole('link', { name: 'Sign up' }),
    ]
    for (const element of order) {
      await user.tab()
      expect(element).toHaveFocus()
    }

    await user.click(screen.getByRole('button', { name: 'Demo credentials' }))
    expect(email).toHaveValue('admin@vajranex.example')
  })

  it('validates inline before calling the API', async () => {
    const { requests } = stubApi({ 'GET /api/v1/auth/session': signedOut })
    renderAt('/sign-in')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Login' }))

    expect(await screen.findByText('Enter your email address.')).toBeInTheDocument()
    expect(screen.getByText('Enter your password.')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
    expect(requests.some((r) => r.url.endsWith('/auth/login'))).toBe(false)
  })

  it('does not flag untouched fields before the first submit (no layout shift on blur)', async () => {
    stubApi({ 'GET /api/v1/auth/session': signedOut })
    renderAt('/sign-in')
    const user = userEvent.setup()

    await user.click(await screen.findByLabelText('Email'))
    await user.tab()
    await user.tab()

    expect(screen.queryByText('Enter your email address.')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Email')).not.toHaveAttribute('aria-invalid')
  })

  it('shows the generic server error for wrong credentials', async () => {
    stubApi({
      'GET /api/v1/auth/session': signedOut,
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/login': () =>
        problem(401, 'unauthenticated', 'Invalid email or password.'),
    })
    renderAt('/sign-in')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Email'), 'asha@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong password')
    await user.click(screen.getByRole('button', { name: 'Login' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.')
  })

  it('shows the password policy on sign up', async () => {
    stubApi({ 'GET /api/v1/auth/session': signedOut })
    renderAt('/sign-up')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Password'), 'short')
    await user.click(screen.getByRole('button', { name: 'Create account' }))

    expect(
      await screen.findByText('Password must be 10 to 128 characters long.'),
    ).toBeInTheDocument()
  })

  it('offers a retry when the API cannot be reached', async () => {
    stubApi({ 'GET /api/v1/auth/session': () => problem(503, 'unavailable', 'Down') })
    renderAt('/dashboard')

    expect(
      await screen.findByRole('heading', { name: 'Cannot reach the VAJRANEX API' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeEnabled()
  })

  it('sends the user to sign in when the session ends while they use the app', async () => {
    let expired = false
    const unauthorized = () => problem(401, 'unauthenticated', 'Your session has expired.')
    const { requests } = stubApi({
      'GET /api/v1/auth/session': () => (expired ? signedOut() : sessionOf()()),
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/refresh': unauthorized,
      'GET /api/v1/watchlist': () =>
        expired
          ? unauthorized()
          : Response.json({ items: [], matches_this_week: 0, cases_flagged: 0 }),
      'GET /api/v1/notifications': () =>
        expired ? unauthorized() : Response.json({ items: [], unread: 0 }),
      'GET /health/ready': () => Response.json(readyBody),
    })
    const router = renderAt('/dashboard')
    const user = userEvent.setup()
    await screen.findByRole('button', { name: 'Account menu for Asha Rao' })

    expired = true
    await user.click(screen.getByRole('link', { name: 'Watchlist' }))

    await screen.findByRole('heading', { name: 'Login' })
    expect(router.state.location.search).toBe('?next=%2Fwatchlist')
    // A 401 is not retried: one watchlist request, one refresh attempt.
    expect(requests.filter((r) => r.url.endsWith('/api/v1/watchlist'))).toHaveLength(1)
  })

  it('does not retry a request the server answered with 404', async () => {
    const { requests } = stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
    })
    renderAt('/cases/00000000-0000-0000-0000-000000000000')

    await screen.findByRole('heading', { name: 'Case not found' })
    // The runs query has one observer: a retry (after TanStack's 1 s delay) would make this two.
    await new Promise((resolve) => setTimeout(resolve, 1500))
    const runs = requests.filter((r) => r.url.includes('-000000000000/investigations'))
    expect(runs).toHaveLength(1)
  })

  it('refreshes once when the access token expired but a refresh cookie exists', async () => {
    let refreshed = false
    const { requests } = stubApi({
      'GET /api/v1/auth/session': () => (refreshed ? sessionOf()() : signedOutSession(true)()),
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/refresh': () => {
        refreshed = true
        return Response.json(demoAccount)
      },
      'GET /health/ready': () => Response.json(readyBody),
    })
    renderAt('/dashboard')

    expect(
      await screen.findByRole('button', { name: 'Account menu for Asha Rao' }),
    ).toBeInTheDocument()
    expect(requests.filter((r) => r.url.endsWith('/auth/refresh'))).toHaveLength(1)
  })
})
