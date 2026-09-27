import createClient from 'openapi-fetch'

import { env } from '@/shared/config/env'

import { createAuthFetch } from './auth-fetch'
import type { paths } from './schema'

/** API origin; same-origin by default (the Vite dev server proxies `/api`). */
export const apiOrigin = env.apiBaseUrl || window.location.origin

/**
 * Typed client for `/api/v1`, generated from the backend OpenAPI schema (`just gen-api`).
 * Sends the session cookies, adds the CSRF header to unsafe requests and refreshes an expired
 * session once (see `createAuthFetch`). Health probes are outside the schema on purpose; see
 * `features/system-status`.
 */
const authFetch = createAuthFetch(apiOrigin)

export const apiClient = createClient<paths>({
  baseUrl: apiOrigin,
  credentials: 'include',
  fetch: authFetch,
})

/** Single-flight session refresh, shared with the client's automatic retry on 401. */
export const refreshSession = authFetch.refreshSession

/** The CSRF token for unsafe requests sent without `apiClient` (uploads with progress). */
export const csrfToken = authFetch.csrfToken
