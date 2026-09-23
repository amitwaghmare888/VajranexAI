import { z } from 'zod'

/** RFC 9457 problem document as returned by every backend error response. */
export const problemSchema = z.object({
  type: z.string(),
  title: z.string(),
  status: z.number(),
  code: z.string(),
  detail: z.string().optional(),
  instance: z.string().optional(),
  request_id: z.string().optional(),
})

export type Problem = z.infer<typeof problemSchema>

/** Error thrown by API helpers; carries the parsed problem document when the server sent one. */
export class ApiError extends Error {
  readonly status: number
  readonly problem: Problem | undefined

  constructor(status: number, message: string, problem?: Problem) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.problem = problem
  }
}

/**
 * Convert a failed response into an `ApiError`.
 * Never throws: a missing or malformed problem body still yields an error with the HTTP status.
 */
export async function toApiError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => undefined)
  const parsed = problemSchema.safeParse(body)
  if (parsed.success) {
    return new ApiError(response.status, parsed.data.detail ?? parsed.data.title, parsed.data)
  }
  return new ApiError(response.status, `Request failed with status ${String(response.status)}`)
}
