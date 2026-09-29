import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData, expectOk } from '@/shared/api/problem'

export const notificationKeys = { all: ['notifications'] as const }

/** New watchlist matches arrive while investigations run; poll gently. */
const REFRESH_MS = 30_000

/** The signed-in user's newest notifications with read state and the unread count. */
export function useNotifications() {
  return useQuery({
    queryKey: notificationKeys.all,
    queryFn: async ({ signal }) =>
      expectData(await apiClient.GET('/api/v1/notifications', { signal })),
    refetchInterval: REFRESH_MS,
  })
}

export function useMarkNotificationRead() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      expectOk(
        await apiClient.POST('/api/v1/notifications/{notification_id}/read', {
          params: { path: { notification_id: id } },
        }),
      )
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
  })
}

export function useMarkAllNotificationsRead() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      expectOk(await apiClient.POST('/api/v1/notifications/read-all'))
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
  })
}
