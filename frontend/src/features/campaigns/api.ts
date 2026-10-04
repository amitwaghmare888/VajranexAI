import { useQuery } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

export const campaignKeys = {
  all: ['campaigns'] as const,
  graph: (id: string) => ['campaigns', 'graph', id] as const,
}

const fetchCampaigns = async ({ signal }: { signal: AbortSignal }) =>
  expectData(await apiClient.GET('/api/v1/campaigns', { signal }))

/** Campaigns of the workspace, highest risk first (detected on every request). */
export function useCampaigns() {
  return useQuery({
    queryKey: campaignKeys.all,
    queryFn: fetchCampaigns,
  })
}

/**
 * One campaign from the (shared, cached) campaign list: `null` when no campaign has this id,
 * which happens when member cases change and detection regroups them.
 */
export function useCampaign(id: string) {
  return useQuery({
    queryKey: campaignKeys.all,
    queryFn: fetchCampaigns,
    enabled: id !== '',
    select: (items) => items.find((item) => item.id === id) ?? null,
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
