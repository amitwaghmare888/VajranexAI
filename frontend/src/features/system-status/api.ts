import { useQuery } from '@tanstack/react-query'

import { toApiError } from '@/shared/api/problem'
import { env } from '@/shared/config/env'

import { readinessSchema, type Readiness } from './types'

/** How often the shell re-checks backend readiness. */
const READINESS_POLL_INTERVAL_MS = 30_000
const SERVICE_UNAVAILABLE = 503

export const systemStatusKeys = {
  readiness: ['system-status', 'readiness'] as const,
}

/**
 * Fetch `/health/ready`. A 503 still carries a valid readiness body (some check failed),
 * so it resolves as data; network failures and other statuses reject.
 */
export async function fetchReadiness(signal?: AbortSignal): Promise<Readiness> {
  const response = await fetch(`${env.apiBaseUrl}/health/ready`, {
    signal: signal ?? null,
    headers: { Accept: 'application/json' },
  })
  if (response.ok || response.status === SERVICE_UNAVAILABLE) {
    return readinessSchema.parse(await response.json())
  }
  throw await toApiError(response)
}

/** Backend readiness, polled in the background. */
export function useReadiness() {
  return useQuery({
    queryKey: systemStatusKeys.readiness,
    queryFn: ({ signal }) => fetchReadiness(signal),
    refetchInterval: READINESS_POLL_INTERVAL_MS,
    retry: false,
  })
}
