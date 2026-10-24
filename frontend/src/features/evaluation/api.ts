import { useQuery } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

/** The latest `just eval` results (read-only). 404 (`ApiError`) when none were written. */
export function useEvaluation() {
  return useQuery({
    queryKey: ['evaluation'],
    queryFn: async ({ signal }) =>
      expectData(await apiClient.GET('/api/v1/evaluation', { signal })),
    staleTime: Infinity, // results change only when someone reruns the evaluation
  })
}
