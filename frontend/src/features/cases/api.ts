import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { ApiError, expectData } from '@/shared/api/problem'

import { addTextEvidence, addUrlEvidence } from '@/features/evidence'

import type { CaseReport, StageId } from './types'

export const caseKeys = {
  all: ['cases'] as const,
  list: (cursor: string | null, filters: CaseFilters = {}) =>
    ['cases', 'list', cursor, filters] as const,
  detail: (id: string) => ['cases', 'detail', id] as const,
  runs: (id: string) => ['cases', 'runs', id] as const,
  report: (id: string) => ['cases', 'report', id] as const,
  claims: (id: string) => ['cases', 'claims', id] as const,
}

/** Cases list filters: a current stage id, or an entity key such as "Phone:+919876543210". */
export interface CaseFilters {
  stage?: StageId | undefined
  entity?: string | undefined
}

/** One page of cases, newest first; `cursor` is the previous page's `next_cursor`. */
export function useCases(cursor: string | null, limit = 20, filters: CaseFilters = {}) {
  return useQuery({
    queryKey: caseKeys.list(cursor, filters),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases', {
          params: {
            query: {
              limit,
              ...(cursor ? { cursor } : {}),
              ...(filters.stage ? { stage: filters.stage } : {}),
              ...(filters.entity ? { entity: filters.entity } : {}),
            },
          },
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
  urls: string[]
  /** Uploads the queued files to the new case; resolves with how many were stored. */
  uploadFiles?: ((caseId: string) => Promise<number>) | undefined
}

/**
 * Create a case, add its evidence (files with progress, pasted text, URL list), then queue an
 * investigation. Returns the case id. Fails when no evidence item could be added; the case
 * then stays, without a run, for the investigator to add evidence. The new case and its queued
 * run go straight into the cache, so the case page opens on the live pipeline, not a skeleton.
 */
export function useCreateInvestigatedCase() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (input: NewCaseInput): Promise<string> => {
      const created = expectData(
        await apiClient.POST('/api/v1/cases', {
          body: { title: input.title, description: input.description ?? null },
        }),
      )
      let added = input.uploadFiles ? await input.uploadFiles(created.id) : 0
      if (input.text.trim()) {
        await addTextEvidence(created.id, input.text, input.kind)
        added++
      }
      if (input.urls.length) added += (await addUrlEvidence(created.id, input.urls)).length
      if (added === 0) throw new Error('None of the evidence could be added to the case.')
      const path = { case_id: created.id }
      const run = expectData(
        await apiClient.POST('/api/v1/cases/{case_id}/investigations', { params: { path } }),
      )
      queryClient.setQueryData(caseKeys.detail(created.id), { ...created, evidence_count: added })
      queryClient.setQueryData(caseKeys.runs(created.id), [run])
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

/** Claims of the latest run with their corroboration chains and newest feedback. */
export function useCaseClaims(caseId: string) {
  return useQuery({
    queryKey: caseKeys.claims(caseId),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases/{case_id}/claims', {
          params: { path: { case_id: caseId } },
          signal,
        }),
      ),
  })
}

/** Confirm or reject a claim (stored for evaluation; never changes the claim). */
export function useClaimFeedback(caseId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (input: { claimId: string; verdict: 'confirmed' | 'rejected' }) =>
      expectData(
        await apiClient.POST('/api/v1/claims/{claim_id}/feedback', {
          params: { path: { claim_id: input.claimId } },
          body: { verdict: input.verdict },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseKeys.claims(caseId) }),
  })
}
