import { useQuery } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

export const campaignKeys = {
  all: ['campaigns'] as const,
  graph: (id: string) => ['campaigns', 'graph', id] as const,
}

/** Campaigns of the workspace, highest risk first (detected on every request). */
export function useCampaigns() {
  return useQuery({
    queryKey: campaignKeys.all,
    queryFn: async ({ signal }) => expectData(await apiClient.GET('/api/v1/campaigns', { signal })),
  })
}

/** Member cases and the identifiers they share, as a graph. */
export function useCampaignGraph(id: string | null) {
  return useQuery({
    queryKey: campaignKeys.graph(id ?? ''),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/campaigns/{campaign_id}/graph', {
          params: { path: { campaign_id: id ?? '' } },
          signal,
        }),
      ),
    enabled: id !== null,
  })
}
