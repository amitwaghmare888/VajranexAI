import { z } from 'zod'

// Health probes are deliberately outside the OpenAPI schema, so the contract is validated at
// runtime here instead of being generated. Mirrors backend app/api/dto/health.py.
export const componentCheckSchema = z.object({
  status: z.enum(['ok', 'fail']),
  detail: z.string().optional(),
})

export const readinessSchema = z.object({
  status: z.enum(['ready', 'not_ready']),
  checks: z.record(z.string(), componentCheckSchema),
})

export type ComponentCheck = z.infer<typeof componentCheckSchema>
export type Readiness = z.infer<typeof readinessSchema>
