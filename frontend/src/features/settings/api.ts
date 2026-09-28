import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

export const settingsKeys = {
  integrations: ['settings', 'integrations'] as const,
}

/** Integration status for the workspace: sources (never keys), gateway, decision model. */
export function useIntegrations() {
  return useQuery({
    queryKey: settingsKeys.integrations,
    queryFn: async ({ signal }) =>
      expectData(await apiClient.GET('/api/v1/workspace/integrations', { signal })),
  })
}

/** Admins only: turn the workspace's offline mode on or off (audited on the server). */
export function useSetOfflineMode() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (enabled: boolean) =>
      expectData(await apiClient.PUT('/api/v1/workspace/offline-mode', { body: { enabled } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: settingsKeys.integrations }),
  })
}
