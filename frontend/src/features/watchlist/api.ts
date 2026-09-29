import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData, expectOk } from '@/shared/api/problem'

import type { WatchlistCreate, WatchlistFilters, WatchlistStatus } from './types'

export const watchlistKeys = {
  all: ['watchlist'] as const,
  list: (filters: WatchlistFilters) => ['watchlist', 'list', filters] as const,
}

// Graph nodes and entity profiles carry the watchlist status (the graph feature's root key).
const GRAPH_ROOT_KEY = ['graph'] as const

/** Entries with matches, and the week's stats (`GET /api/v1/watchlist`). */
export function useWatchlist(filters: WatchlistFilters = {}) {
  return useQuery({
    queryKey: watchlistKeys.list(filters),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/watchlist', {
          params: {
            query: {
              type: filters.type,
              status: filters.status,
              q: filters.q?.trim() ? filters.q : undefined,
            },
          },
          signal,
        }),
      ),
    placeholderData: keepPreviousData,
  })
}

function useInvalidateWatchlist() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: watchlistKeys.all }),
      queryClient.invalidateQueries({ queryKey: GRAPH_ROOT_KEY }),
    ])
}

export function useAddToWatchlist() {
  const invalidate = useInvalidateWatchlist()
  return useMutation({
    mutationFn: async (body: WatchlistCreate) =>
      expectData(await apiClient.POST('/api/v1/watchlist', { body })),
    onSuccess: invalidate,
  })
}

export function useUpdateWatchlistEntry() {
  const invalidate = useInvalidateWatchlist()
  return useMutation({
    mutationFn: async (input: { id: string; status?: WatchlistStatus; note?: string }) =>
      expectData(
        await apiClient.PATCH('/api/v1/watchlist/{entry_id}', {
          params: { path: { entry_id: input.id } },
          body: { status: input.status, note: input.note },
        }),
      ),
    onSuccess: invalidate,
  })
}

export function useRemoveFromWatchlist() {
  const invalidate = useInvalidateWatchlist()
  return useMutation({
    mutationFn: async (id: string) => {
      expectOk(
        await apiClient.DELETE('/api/v1/watchlist/{entry_id}', {
          params: { path: { entry_id: id } },
        }),
      )
    },
    onSuccess: invalidate,
  })
}
