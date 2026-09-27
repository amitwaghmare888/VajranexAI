import { useQuery } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

export const dashboardKeys = { summary: ['dashboard', 'summary'] as const }

/** Poll faster while investigations run so the live card and counts move. */
const LIVE_REFRESH_MS = 5_000
const IDLE_REFRESH_MS = 30_000

/** Workspace summary (`GET /api/v1/dashboard/summary`, cached server-side for 10 s). */
export function useDashboardSummary() {
  return useQuery({
    queryKey: dashboardKeys.summary,
    queryFn: async ({ signal }) =>
      expectData(await apiClient.GET('/api/v1/dashboard/summary', { signal })),
    refetchInterval: (query) =>
      query.state.data?.running.length ? LIVE_REFRESH_MS : IDLE_REFRESH_MS,
  })
}
