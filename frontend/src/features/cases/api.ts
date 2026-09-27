import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { ApiError, expectData } from '@/shared/api/problem'

import type { CaseReport } from './types'

export const caseKeys = {
  all: ['cases'] as const,
  list: (cursor: string | null) => ['cases', 'list', cursor] as const,
  detail: (id: string) => ['cases', 'detail', id] as const,
  runs: (id: string) => ['cases', 'runs', id] as const,
  report: (id: string) => ['cases', 'report', id] as const,
}

/** One page of cases, newest first; `cursor` is the previous page's `next_cursor`. */
export function useCases(cursor: string | null, limit = 20) {
  return useQuery({
    queryKey: caseKeys.list(cursor),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases', {
          params: { query: { limit, ...(cursor ? { cursor } : {}) } },
          signal,
        }),
      ),
  })
}

/** One case; idle while `caseId` is empty. */
export function useCase(caseId: string) {
  return useQuery({
    queryKey: caseKeys.detail(caseId),
    enabled: caseId !== '',
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases/{case_id}', {
          params: { path: { case_id: caseId } },
          signal,
        }),
      ),
  })
}

/** Investigation runs of a case, newest first (the first one drives the live timeline). */
export function useCaseRuns(caseId: string) {
  return useQuery({
    queryKey: caseKeys.runs(caseId),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases/{case_id}/investigations', {
          params: { path: { case_id: caseId } },
          signal,
        }),
      ),
  })
}

/**
 * Latest report, or `null` before the first successful investigation (the API answers 404).
 * Pass `enabled: false` until a run has succeeded, so the page makes no failing request.
 */
export function useCaseReport(caseId: string, enabled = true) {
  return useQuery({
    queryKey: caseKeys.report(caseId),
    enabled,
    queryFn: async ({ signal }): Promise<CaseReport | null> => {
      try {
        return expectData(
          await apiClient.GET('/api/v1/cases/{case_id}/report', {
            params: { path: { case_id: caseId } },
            signal,
          }),
        )
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null
        throw error
      }
    },
  })
}

interface NewCaseInput {
  title: string
  description?: string | undefined
  text: string
  kind: 'text' | 'chat'
}

/** Create a case, add the pasted evidence, then queue an investigation. Returns the case id. */
export function useCreateInvestigatedCase() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ title, description, text, kind }: NewCaseInput): Promise<string> => {
      const created = expectData(
        await apiClient.POST('/api/v1/cases', {
          body: { title, description: description ?? null },
        }),
      )
      const path = { case_id: created.id }
      expectData(
        await apiClient.POST('/api/v1/cases/{case_id}/evidence', {
          params: { path },
          body: { text, kind, source_name: 'Pasted text' },
        }),
      )
      expectData(
        await apiClient.POST('/api/v1/cases/{case_id}/investigations', { params: { path } }),
      )
      return created.id
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.all }),
  })
}

export function useStartInvestigation(caseId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () =>
      expectData(
        await apiClient.POST('/api/v1/cases/{case_id}/investigations', {
          params: { path: { case_id: caseId } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.runs(caseId) }),
  })
}
