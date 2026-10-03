import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'

import { authKeys } from '@/features/auth'
import { ApiError } from '@/shared/api/problem'

/** Server data is considered fresh for this long before a background refetch. */
const QUERY_STALE_TIME_MS = 30_000
const QUERY_RETRY_COUNT = 1
const HTTP_UNAUTHORIZED = 401
const HTTP_SERVER_ERROR = 500

/** Retry network failures and 5xx once; a 4xx answer (missing, forbidden, expired) is final. */
function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status < HTTP_SERVER_ERROR) return false
  return failureCount < QUERY_RETRY_COUNT
}

/**
 * TanStack Query client with app-wide defaults. A 401 that survived the silent refresh means the
 * session has ended (expired, or signed out in another tab): the session is checked again, so
 * `RequireAuth` sends the user to sign in and back to this page afterwards.
 */
export function createQueryClient(): QueryClient {
  const onError = (error: unknown) => {
    if (error instanceof ApiError && error.status === HTTP_UNAUTHORIZED) {
      void client.invalidateQueries({ queryKey: authKeys.me })
    }
  }
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        staleTime: QUERY_STALE_TIME_MS,
        retry: shouldRetry,
        refetchOnWindowFocus: false,
      },
    },
  })
  return client
}
