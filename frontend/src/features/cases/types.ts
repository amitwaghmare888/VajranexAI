import { z } from 'zod'

import type { components } from '@/shared/api/schema'

type Schemas = components['schemas']

export type CaseSummary = Schemas['CaseOut']
export type StageId = NonNullable<CaseSummary['current_stage']>
export type CasePage = Schemas['CasePageOut']
export type EvidenceItem = Schemas['EvidenceOut']
export type InvestigationRun = Schemas['InvestigationRunOut']
export type CaseReport = Schemas['CaseReport']
export type ReportClaim = Schemas['ReportClaim']
export type ReportIdentifier = Schemas['ReportIdentifier']
export type ReportPrediction = Schemas['ReportPrediction']
export type CaseClaim = Schemas['ClaimOut']
export type ChainLink = Schemas['ChainLinkOut']

// The SSE stream is outside the OpenAPI schema (a streaming response), so its events are
// validated here. Mirrors backend app/api/v1/dto/investigations.py InvestigationEventOut.
export const investigationEventSchema = z.object({
  seq: z.number(),
  node: z.string(),
  status: z.enum(['started', 'succeeded', 'failed', 'skipped', 'info', 'progress']),
  message: z.string(),
  duration_ms: z.number().nullish(),
  // Sub-progress counts ("progress" events) and the stage (classify_stage's final event).
  done: z.number().nullish(),
  total: z.number().nullish(),
  stage: z.object({ current: z.string().nullable(), reached: z.array(z.string()) }).nullish(),
  created_at: z.string(),
})

export type InvestigationEvent = z.infer<typeof investigationEventSchema>
