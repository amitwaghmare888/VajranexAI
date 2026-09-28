import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

import type { DashboardRange } from './types'

export const dashboardKeys = {
  all: ['dashboard'] as const,
  summary: (range: DashboardRange) => ['dashboard', 'summary', range] as const,
}

/** Poll faster while investigations run so the live card and counts move. */
const LIVE_REFRESH_MS = 5_000
const IDLE_REFRESH_MS = 30_000

/** Workspace summary over `range` (`GET /api/v1/dashboard/summary`, cached server-side for
 * 10 s). The previous range's data stays on screen while a new range loads. */
export function useDashboardSummary(range: DashboardRange) {
  return useQuery({
    queryKey: dashboardKeys.summary(range),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/dashboard/summary', {
          params: { query: { range } },
          signal,
        }),
      ),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.running.length ? LIVE_REFRESH_MS : IDLE_REFRESH_MS,
  })
}
