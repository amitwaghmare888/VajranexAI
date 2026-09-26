import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation, useSearchParams } from 'react-router'

import { useMe } from '../api'
import { safeRedirectPath, signInPathFor } from '../lib/safe-redirect'
import { SessionError, SessionSkeleton } from './session-states'

/**
 * Layout route for the signed-in app. Signed-out visitors go to `/sign-in?next=<here>` and
 * come back to this page after signing in.
 */
export function RequireAuth() {
  const location = useLocation()
  const { data: account, isPending, isError, isFetching, refetch } = useMe()

  if (isPending) return <SessionSkeleton />
  if (isError) {
    return (
      <SessionError
        retrying={isFetching}
        onRetry={() => {
          void refetch()
        }}
      />
    )
  }
  if (account === null) return <Navigate to={signInPathFor(location)} replace />
  return <Outlet />
}

/** Wraps Sign in / Sign up: an already signed-in user is sent on to the app. */
export function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const [searchParams] = useSearchParams()
  const { data: account } = useMe()

  if (account) return <Navigate to={safeRedirectPath(searchParams.get('next'))} replace />
  // While the session check runs (or fails), the form stays usable.
  return children
}
