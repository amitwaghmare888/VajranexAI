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
  /** Field-level validation errors (422): `loc` is e.g. `["body", "password"]`. */
  errors: z
    .array(z.object({ loc: z.array(z.union([z.string(), z.number()])), msg: z.string() }))
    .optional(),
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
  return apiErrorFromBody(response.status, body)
}

/**
 * Build an `ApiError` from an already-parsed error body (as `openapi-fetch` returns it).
 * Never throws; a body that is not a problem document yields a generic message.
 */
export function apiErrorFromBody(status: number, body: unknown): ApiError {
  const parsed = problemSchema.safeParse(body)
  if (parsed.success) {
    return new ApiError(status, parsed.data.detail ?? parsed.data.title, parsed.data)
  }
  return new ApiError(status, `Request failed with status ${String(status)}`)
}

interface ClientResult<T> {
  data?: T
  error?: unknown
  response: Response
}

/** Return the body of a successful `apiClient` call, or throw its `ApiError`. */
export function expectData<T>(result: ClientResult<T>): T {
  if (!result.response.ok || result.data === undefined) {
    throw apiErrorFromBody(result.response.status, result.error)
  }
  return result.data
}

/** Throw the `ApiError` of a failed `apiClient` call that has no response body (e.g. 204). */
export function expectOk(result: ClientResult<unknown>): void {
  if (!result.response.ok) throw apiErrorFromBody(result.response.status, result.error)
}
