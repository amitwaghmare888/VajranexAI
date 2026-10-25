import { lazy, Suspense, type ComponentType, type ReactNode } from 'react'
import { Navigate, type RouteObject } from 'react-router'

import { RequireAuth, SessionSkeleton } from '@/features/auth'

import type { RouteHandle } from './route-handle'
import { RouteErrorBoundary } from './route-error-boundary'
import { AuthSkeleton, PageSkeleton } from './route-skeletons'

/** Lazy-load a named export so every page ships in its own chunk. */
function lazyNamed<M extends Record<string, unknown>>(load: () => Promise<M>, name: keyof M) {
  return lazy(async () => ({ default: (await load())[name] as ComponentType }))
}

const AppShell = lazyNamed(() => import('./layout/app-shell'), 'AppShell')
const DashboardPage = lazyNamed(() => import('@/pages/dashboard-page'), 'DashboardPage')
const CasesPage = lazyNamed(() => import('@/pages/cases-page'), 'CasesPage')
const NewCasePage = lazyNamed(() => import('@/pages/new-case-page'), 'NewCasePage')
const CasePage = lazyNamed(() => import('@/pages/case-page'), 'CasePage')
const EntityPage = lazyNamed(() => import('@/pages/entity-page'), 'EntityPage')
const GraphPage = lazyNamed(() => import('@/pages/graph-page'), 'GraphPage')
const QuickCheckPage = lazyNamed(() => import('@/pages/quick-check-page'), 'QuickCheckPage')
const WatchlistPage = lazyNamed(() => import('@/pages/watchlist-page'), 'WatchlistPage')
const CampaignsPage = lazyNamed(() => import('@/pages/campaigns-page'), 'CampaignsPage')
const CampaignPage = lazyNamed(() => import('@/pages/campaign-page'), 'CampaignPage')
const SettingsPage = lazyNamed(() => import('@/pages/settings-page'), 'SettingsPage')
const CaseReportPrintPage = lazyNamed(
  () => import('@/pages/case-report-print-page'),
  'CaseReportPrintPage',
)
const NotFoundPage = lazyNamed(() => import('@/pages/not-found-page'), 'NotFoundPage')
const SignInPage = lazyNamed(() => import('@/pages/sign-in-page'), 'SignInPage')
const SignUpPage = lazyNamed(() => import('@/pages/sign-up-page'), 'SignUpPage')

const route = (
  path: string,
  title: string,
  element: ReactNode,
  fallback: ReactNode,
  parent?: RouteHandle['parent'],
): RouteObject => ({
  path,
  element: <Suspense fallback={fallback}>{element}</Suspense>,
  errorElement: <RouteErrorBoundary />,
  handle: { title, parent } satisfies RouteHandle,
})

const page = (path: string, title: string, element: ReactNode, parent?: RouteHandle['parent']) =>
  route(path, title, element, <PageSkeleton />, parent)

const CASES = { title: 'Cases', to: '/cases' }

/**
 * Route table (React Router library mode). Every page, the app shell and the auth pages are
 * lazy chunks with skeleton fallbacks. `/sign-in` and `/sign-up` are public; everything else
 * requires a session (`RequireAuth` redirects to `/sign-in?next=...`). `/` is reserved for the
 * public landing page (Sprint 4); until then it redirects to the dashboard.
 */
export const routes: RouteObject[] = [
  route('sign-in', 'Sign in', <SignInPage />, <AuthSkeleton />),
  route('sign-up', 'Sign up', <SignUpPage />, <AuthSkeleton />),
  {
    element: <RequireAuth />,
    errorElement: <RouteErrorBoundary />,
    children: [
      // The printable report has no app shell (light, A4).
      page('cases/:caseId/report/print', 'Case report', <CaseReportPrintPage />),
      {
        element: (
          <Suspense fallback={<SessionSkeleton />}>
            <AppShell />
          </Suspense>
        ),
        errorElement: <RouteErrorBoundary />,
        children: [
          { index: true, element: <Navigate to="/dashboard" replace /> },
          page('dashboard', 'Dashboard', <DashboardPage />),
          page('cases', 'Cases', <CasesPage />),
          page('cases/new', 'New case', <NewCasePage />, CASES),
          page('cases/:caseId', 'Case', <CasePage />, CASES),
          page('graph', 'Graph', <GraphPage />),
          page('entities/:entityKey', 'Entity', <EntityPage />, { title: 'Graph', to: '/graph' }),
          page('quick-check', 'Quick Check', <QuickCheckPage />),
          page('watchlist', 'Watchlist', <WatchlistPage />),
          page('campaigns', 'Campaigns', <CampaignsPage />),
          page('campaigns/:campaignId', 'Campaign', <CampaignPage />, {
            title: 'Campaigns',
            to: '/campaigns',
          }),
          page('settings', 'Settings', <SettingsPage />),
          page('*', 'Not found', <NotFoundPage />),
        ],
      },
    ],
  },
]
