import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'

export const graphKeys = {
  all: ['graph'] as const,
  case: (caseId: string, depth: number) => ['graph', 'case', caseId, depth] as const,
  workspace: () => ['graph', 'workspace'] as const,
  neighbourhood: (key: string, depth: number) => ['graph', 'node', key, depth] as const,
  entity: (key: string) => ['graph', 'entity', key] as const,
}

/** A case's graph: depth 1 is the case, 2 and 3 add cases sharing real identifiers. The
 * previous depth stays on screen while the next one loads. */
export function useCaseGraph(caseId: string, depth: number, enabled = true) {
  return useQuery({
    queryKey: graphKeys.case(caseId, depth),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases/{case_id}/graph', {
          params: { path: { case_id: caseId }, query: { depth } },
          signal,
        }),
      ),
    placeholderData: keepPreviousData,
    enabled,
  })
}

/** Every node and edge of the workspace (capped at 2,000 nodes by the server). */
export function useWorkspaceGraph(enabled = true) {
  return useQuery({
    queryKey: graphKeys.workspace(),
    queryFn: async ({ signal }) => expectData(await apiClient.GET('/api/v1/graph', { signal })),
    enabled,
  })
}

/** Nodes within `depth` (1 or 2) hops of an entity, for its profile's local graph. */
export function useNeighbourhood(key: string, depth: number) {
  return useQuery({
    queryKey: graphKeys.neighbourhood(key, depth),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/graph/nodes/{key}/neighbourhood', {
          params: { path: { key }, query: { depth } },
          signal,
        }),
      ),
    placeholderData: keepPreviousData,
  })
}

/** Everything the workspace knows about one entity (cases, verdicts, claims, excerpts). */
export function useEntityProfile(key: string | null) {
  return useQuery({
    queryKey: graphKeys.entity(key ?? ''),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/entities/{key}', {
          params: { path: { key: key ?? '' } },
          signal,
        }),
      ),
    enabled: key !== null,
  })
}
