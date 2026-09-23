import type { ReactNode } from 'react'
import { Navigate, type RouteObject } from 'react-router'

import { CasesPage } from '@/pages/cases-page'
import { DashboardPage } from '@/pages/dashboard-page'
import { NotFoundPage } from '@/pages/not-found-page'
import { QuickCheckPage } from '@/pages/quick-check-page'
import { SettingsPage } from '@/pages/settings-page'
import { WatchlistPage } from '@/pages/watchlist-page'

import { AppShell } from './layout/app-shell'
import type { RouteHandle } from './route-handle'
import { RouteErrorBoundary } from './route-error-boundary'

const page = (path: string, title: string, element: ReactNode): RouteObject => ({
  path,
  element,
  errorElement: <RouteErrorBoundary />,
  handle: { title } satisfies RouteHandle,
})

/**
 * Route table (React Router library mode). `/` is reserved for the public landing page
 * (Sprint 4); until then it redirects to the dashboard.
 */
export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    errorElement: <RouteErrorBoundary />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      page('dashboard', 'Dashboard', <DashboardPage />),
      page('cases', 'Cases', <CasesPage />),
      page('quick-check', 'Quick Check', <QuickCheckPage />),
      page('watchlist', 'Watchlist', <WatchlistPage />),
      page('settings', 'Settings', <SettingsPage />),
      page('*', 'Not found', <NotFoundPage />),
    ],
  },
]
