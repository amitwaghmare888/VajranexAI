import { QueryClient } from '@tanstack/react-query'

/** Server data is considered fresh for this long before a background refetch. */
const QUERY_STALE_TIME_MS = 30_000
const QUERY_RETRY_COUNT = 1

/** TanStack Query client with app-wide defaults. */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: QUERY_STALE_TIME_MS,
        retry: QUERY_RETRY_COUNT,
        refetchOnWindowFocus: false,
      },
    },
  })
}
