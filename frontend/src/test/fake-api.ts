import { vi } from 'vitest'

type Handler = (request: Request) => Response | Promise<Response>

/** A signed-in account as `GET /api/v1/auth/me` returns it. */
export const demoAccount = {
  id: 'user-1',
  email: 'asha@example.com',
  name: 'Asha Rao',
  role: 'investigator' as 'admin' | 'investigator' | 'viewer',
  workspace: { id: 'ws-1', name: 'Cyber Cell Navi Mumbai' },
}

/** `GET /api/v1/auth/session` handler for a signed-in user. */
export const sessionOf =
  (account: typeof demoAccount = demoAccount) =>
  () =>
    Response.json({ authenticated: true, can_refresh: false, account })

/** `GET /api/v1/auth/session` handler for a signed-out visitor. */
export const signedOutSession =
  (canRefresh = false) =>
  () =>
    Response.json({ authenticated: false, can_refresh: canRefresh, account: null })

export const readyBody = {
  status: 'ready',
  checks: {
    database: { status: 'ok' },
    llm_gateway: {
      status: 'disabled',
      detail: 'Off: LLM_ENABLED is false (offline mode)',
      optional: true,
    },
    decision_model: {
      status: 'ok',
      detail: 'Keyword rules; no model to load',
      optional: true,
    },
  },
}

export function problem(status: number, code: string, detail: string): Response {
  return Response.json(
    { type: `urn:vajranex:problem:${code}`, title: code, status, code, detail },
    { status, headers: { 'Content-Type': 'application/problem+json' } },
  )
}

/**
 * Replace global `fetch` with a router keyed by `"METHOD /path"`. Unknown routes return 404.
 * Accepts both `fetch(url, init)` and `fetch(request)` call styles.
 */
export function stubApi(handlers: Record<string, Handler>) {
  const requests: Request[] = []
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request =
      input instanceof Request
        ? input
        : new Request(new URL(String(input), window.location.origin), init)
    requests.push(request)
    const handler = handlers[`${request.method} ${new URL(request.url).pathname}`]
    return handler ? handler(request) : problem(404, 'not_found', 'No such route in test')
  })
  vi.stubGlobal('fetch', fetchMock)
  return { fetchMock, requests }
}
