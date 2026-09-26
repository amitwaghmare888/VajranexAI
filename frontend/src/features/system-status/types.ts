import { z } from 'zod'

// Health probes are deliberately outside the OpenAPI schema, so the contract is validated at
// runtime here instead of being generated. Mirrors backend app/api/dto/health.py.
export const checkStatusSchema = z.enum(['ok', 'fail', 'disabled', 'unavailable'])

export const componentCheckSchema = z.object({
  status: checkStatusSchema,
  detail: z.string().optional(),
  /** Optional dependencies (LLM gateway, decision model) never make the API not ready. */
  optional: z.boolean().optional(),
})

export const readinessSchema = z.object({
  status: z.enum(['ready', 'not_ready']),
  checks: z.record(z.string(), componentCheckSchema),
})

export type CheckStatus = z.infer<typeof checkStatusSchema>
export type ComponentCheck = z.infer<typeof componentCheckSchema>
export type Readiness = z.infer<typeof readinessSchema>
