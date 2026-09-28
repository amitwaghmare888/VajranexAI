import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiClient } from '@/shared/api/client'
import { expectData } from '@/shared/api/problem'
import { uploadFile } from '@/shared/api/upload'

import type { EvidenceUpload } from './types'

/** Under the `cases` prefix, so invalidating a case's queries refreshes these too. */
export const evidenceKeys = {
  list: (caseId: string) => ['cases', 'evidence', caseId] as const,
  timeline: (caseId: string) => ['cases', 'timeline', caseId] as const,
}

/** Evidence of a case in upload order, derived items included (`parent_evidence_id`). */
export function useCaseEvidence(caseId: string) {
  return useQuery({
    queryKey: evidenceKeys.list(caseId),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases/{case_id}/evidence', {
          params: { path: { case_id: caseId } },
          signal,
        }),
      ),
  })
}

/** Evidence in the order it happened, with stage hints per item. */
export function useCaseTimeline(caseId: string) {
  return useQuery({
    queryKey: evidenceKeys.timeline(caseId),
    queryFn: async ({ signal }) =>
      expectData(
        await apiClient.GET('/api/v1/cases/{case_id}/timeline', {
          params: { path: { case_id: caseId } },
          signal,
        }),
      ),
  })
}

/** Upload one file with progress; resolves with the stored item (or the existing duplicate). */
export async function uploadEvidenceFile(
  caseId: string,
  file: File,
  onProgress: (share: number) => void,
): Promise<EvidenceUpload> {
  const path = `/api/v1/cases/${encodeURIComponent(caseId)}/evidence/files`
  const { body } = await uploadFile(path, file, onProgress)
  return body as EvidenceUpload // the backend contract (EvidenceUploadOut)
}

export async function addTextEvidence(caseId: string, text: string, kind: 'text' | 'chat') {
  return expectData(
    await apiClient.POST('/api/v1/cases/{case_id}/evidence', {
      params: { path: { case_id: caseId } },
      body: { text, kind, source_name: kind === 'chat' ? 'Pasted chat' : 'Pasted text' },
    }),
  )
}

export async function addUrlEvidence(caseId: string, urls: string[]) {
  return expectData(
    await apiClient.POST('/api/v1/cases/{case_id}/evidence/urls', {
      params: { path: { case_id: caseId } },
      body: { urls },
    }),
  )
}

/** Add pasted text or a URL list to an existing case and refresh its evidence. */
export function useAddEvidence(caseId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (input: { text?: string; kind?: 'text' | 'chat'; urls?: string[] }) => {
      if (input.text) await addTextEvidence(caseId, input.text, input.kind ?? 'text')
      if (input.urls?.length) await addUrlEvidence(caseId, input.urls)
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cases'] }),
  })
}

/** Add the simulated SIM swap events for `phone` (KAVACH simulation; labelled simulated). */
export function useSimulateSimSwap(caseId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (phone: string) =>
      expectData(
        await apiClient.POST('/api/v1/cases/{case_id}/evidence/telecom-simulation', {
          params: { path: { case_id: caseId } },
          body: { phone },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['cases'] }),
  })
}

/** Split a URL box into lines (blank lines and surrounding spaces dropped). */
export function urlLines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
}
