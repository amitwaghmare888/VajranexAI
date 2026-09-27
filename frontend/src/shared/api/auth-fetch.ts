import { z } from 'zod'

import { toApiError } from './problem'

export const CSRF_HEADER = 'X-CSRF-Token'
const CSRF_PATH = '/api/v1/auth/csrf'
const REFRESH_PATH = '/api/v1/auth/refresh'
const UNSAFE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])
/** A 401 from these means "wrong credentials" or "no session", never "access token expired". */
const NO_REFRESH_PATHS = [
  '/api/v1/auth/login',
  '/api/v1/auth/signup',
  '/api/v1/auth/logout',
  REFRESH_PATH,
  CSRF_PATH,
]
const HTTP_UNAUTHORIZED = 401
const HTTP_FORBIDDEN = 403

const csrfResponseSchema = z.object({ csrf_token: z.string() })
const csrfFailureSchema = z.object({ code: z.literal('csrf_failed') })

type FetchLike = (input: Request) => Promise<Response>

/**
 * The wrapped fetch, plus the same single-flight refresh and CSRF token for callers that
 * cannot go through fetch (file uploads with progress use XMLHttpRequest).
 */
export type AuthFetch = FetchLike & {
  refreshSession: () => Promise<boolean>
  csrfToken: (refetch?: boolean) => Promise<string>
}

/**
 * Wrap `fetch` with the two things cookie auth needs on every call:
 *
 * 1. CSRF: unsafe requests carry `X-CSRF-Token`. The token is fetched once from
 *    `/auth/csrf` and kept in memory; if the server rejects it (cookie expired) it is fetched
 *    again and the request retried once.
 * 2. Silent refresh: a 401 triggers `POST /auth/refresh` and one retry. Refresh is
 *    single-flight: concurrent 401s share one in-flight refresh, so a burst of expired requests
 *    never presents the same refresh token twice.
 *
 * @param baseUrl Absolute API origin (no trailing slash).
 * @param fetchImpl Transport; defaults to the global `fetch`, looked up at call time.
 * @returns A fetch function for `openapi-fetch` with `refreshSession` attached. It never throws
 *   for HTTP errors; network errors propagate unchanged.
 */
export function createAuthFetch(baseUrl: string, fetchImpl?: FetchLike): AuthFetch {
  const transport: FetchLike = (request) => (fetchImpl ?? globalThis.fetch)(request)
  let csrfToken: string | undefined
  let csrfInFlight: Promise<string> | undefined
  let refreshInFlight: Promise<boolean> | undefined

  function getCsrfToken(): Promise<string> {
    if (csrfToken) return Promise.resolve(csrfToken)
    csrfInFlight ??= (async () => {
      const response = await transport(
        new Request(`${baseUrl}${CSRF_PATH}`, { credentials: 'include' }),
      )
      if (!response.ok) throw await toApiError(response)
      csrfToken = csrfResponseSchema.parse(await response.json()).csrf_token
      return csrfToken
    })().finally(() => {
      csrfInFlight = undefined
    })
    return csrfInFlight
  }

  async function send(request: Request, mayRetryCsrf = true): Promise<Response> {
    if (!UNSAFE_METHODS.has(request.method)) return transport(request)
    const retryCopy = mayRetryCsrf ? request.clone() : undefined
    request.headers.set(CSRF_HEADER, await getCsrfToken())
    const response = await transport(request)
    if (retryCopy && response.status === HTTP_FORBIDDEN && (await isCsrfFailure(response))) {
      csrfToken = undefined
      return send(retryCopy, false)
    }
    return response
  }

  function refreshSession(): Promise<boolean> {
    refreshInFlight ??= send(
      new Request(`${baseUrl}${REFRESH_PATH}`, { method: 'POST', credentials: 'include' }),
    )
      .then((response) => response.ok)
      .catch(() => false)
      .finally(() => {
        refreshInFlight = undefined
      })
    return refreshInFlight
  }

  const authFetch: FetchLike = async (request) => {
    const retryCopy = request.clone()
    const response = await send(request)
    if (response.status !== HTTP_UNAUTHORIZED || isNoRefreshPath(request.url)) return response
    return (await refreshSession()) ? send(retryCopy) : response
  }
  const csrf = (refetch = false) => {
    if (refetch) csrfToken = undefined
    return getCsrfToken()
  }
  return Object.assign(authFetch, { refreshSession, csrfToken: csrf })
}

function isNoRefreshPath(url: string): boolean {
  const { pathname } = new URL(url)
  return NO_REFRESH_PATHS.includes(pathname)
}

async function isCsrfFailure(response: Response): Promise<boolean> {
  const body: unknown = await response
    .clone()
    .json()
    .catch(() => undefined)
  return csrfFailureSchema.safeParse(body).success
}
