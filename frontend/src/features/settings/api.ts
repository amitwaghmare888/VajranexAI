import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { authKeys, type Role } from '@/features/auth'
import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

import type { AuditPage } from './types'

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

export const workspaceKeys = {
  members: ['settings', 'members'] as const,
  audit: (filters: AuditFilters) => ['settings', 'audit', filters] as const,
}

/** Audit-log filters: one action and/or one acting member (by id). */
export interface AuditFilters {
  action?: string | undefined
  actor?: string | undefined
}

/** Members of the caller's workspace, oldest account first. */
export function useMembers() {
  return useQuery({
    queryKey: workspaceKeys.members,
    queryFn: async ({ signal }) =>
      expectData(await apiClient.GET('/api/v1/workspace/members', { signal })),
  })
}

/** Admins only: rename the workspace (audited); refreshes the account so the shell shows it. */
export function useRenameWorkspace() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (name: string) =>
      expectData(await apiClient.PATCH('/api/v1/workspace', { body: { name } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: authKeys.me }),
  })
}

/** Admins only: change a member's role or active state (never their own; audited). */
export function useUpdateMember() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (input: { userId: string; role?: Role; isActive?: boolean }) =>
      expectData(
        await apiClient.PATCH('/api/v1/workspace/members/{user_id}', {
          params: { path: { user_id: input.userId } },
          body: { role: input.role ?? null, is_active: input.isActive ?? null },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: workspaceKeys.members }),
  })
}

const AUDIT_PAGE_SIZE = 25

/** Admins only: the workspace audit log, newest first, one page per `fetchNextPage`. */
export function useAuditLog(filters: AuditFilters, enabled: boolean) {
  return useInfiniteQuery({
    queryKey: workspaceKeys.audit(filters),
    enabled,
    initialPageParam: null as string | null,
    getNextPageParam: (page: AuditPage) => page.next_cursor,
    queryFn: async ({ pageParam, signal }): Promise<AuditPage> =>
      expectData(
        await apiClient.GET('/api/v1/workspace/audit-log', {
          params: {
            query: {
              limit: AUDIT_PAGE_SIZE,
              ...(pageParam ? { cursor: pageParam } : {}),
              ...(filters.action ? { action: filters.action } : {}),
              ...(filters.actor ? { actor: filters.actor } : {}),
            },
          },
          signal,
        }),
      ),
  })
}
