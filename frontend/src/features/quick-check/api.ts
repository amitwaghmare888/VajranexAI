import { useMutation } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

/** Same as the backend default QUICK_CHECK_MAX_CHARS; the server checks it too. */
export const QUICK_CHECK_MAX_CHARS = 4000

/**
 * Rate one message or link. Nothing is stored (no case, graph or claim rows); the server
 * writes only an audit entry without the text. Fails with a 429 `ApiError` when the per-user
 * limit is reached.
 */
export function useQuickCheck() {
  return useMutation({
    mutationFn: async (text: string) =>
      expectData(await apiClient.POST('/api/v1/quick-check', { body: { text } })),
  })
}
