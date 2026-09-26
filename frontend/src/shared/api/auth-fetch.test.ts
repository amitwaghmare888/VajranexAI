import { describe, expect, it, vi } from 'vitest'

import { createAuthFetch, CSRF_HEADER } from './auth-fetch'

const ORIGIN = 'http://api.test'

function problem(status: number, code: string): Response {
  return Response.json({ type: 'x', title: code, status, code }, { status })
}

/** Transport that answers by `METHOD /path` and records every request. */
function transport(routes: Record<string, (request: Request) => Response | Promise<Response>>) {
  const seen: { method: string; path: string; csrf: string | null }[] = []
  const fn = vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname
    seen.push({ method: request.method, path, csrf: request.headers.get(CSRF_HEADER) })
    const route = routes[`${request.method} ${path}`]
    return route ? route(request) : problem(404, 'not_found')
  })
  return { fn, seen }
}

const req = (path: string, method = 'GET') => new Request(`${ORIGIN}${path}`, { method })

describe('createAuthFetch', () => {
  it('adds the CSRF header to unsafe requests only, fetching the token once', async () => {
    const { fn, seen } = transport({
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok-1' }),
      'POST /api/v1/things': () => new Response(null, { status: 204 }),
      'GET /api/v1/things': () => Response.json([]),
    })
    const authFetch = createAuthFetch(ORIGIN, fn)

    await authFetch(req('/api/v1/things', 'POST'))
    await authFetch(req('/api/v1/things', 'POST'))
    await authFetch(req('/api/v1/things'))

    expect(seen.filter((r) => r.path === '/api/v1/auth/csrf')).toHaveLength(1)
    expect(seen.filter((r) => r.method === 'POST').map((r) => r.csrf)).toEqual(['tok-1', 'tok-1'])
    expect(seen.at(-1)?.csrf).toBeNull()
  })

  it('refetches the CSRF token and retries once when the server rejects it', async () => {
    let tokens = 0
    let posts = 0
    const { fn } = transport({
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: `tok-${String(++tokens)}` }),
      'POST /api/v1/things': (request) =>
        ++posts === 1 && request.headers.get(CSRF_HEADER) === 'tok-1'
          ? problem(403, 'csrf_failed')
          : new Response(null, { status: 204 }),
    })

    const response = await createAuthFetch(ORIGIN, fn)(req('/api/v1/things', 'POST'))

    expect(response.status).toBe(204)
    expect(tokens).toBe(2)
  })

  it('shares one in-flight refresh between concurrent 401s, then retries each request', async () => {
    let refreshed = false
    let refreshCalls = 0
    let releaseRefresh: () => void = () => undefined
    const { fn } = transport({
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/refresh': async () => {
        refreshCalls += 1
        await new Promise<void>((resolve) => {
          releaseRefresh = resolve
        })
        refreshed = true
        return Response.json({})
      },
      'GET /api/v1/auth/me': () => (refreshed ? Response.json({ id: 'u' }) : problem(401, 'x')),
      'GET /api/v1/cases/1': () => (refreshed ? Response.json({ id: '1' }) : problem(401, 'x')),
    })
    const authFetch = createAuthFetch(ORIGIN, fn)

    const pending = Promise.all([
      authFetch(req('/api/v1/auth/me')),
      authFetch(req('/api/v1/cases/1')),
      authFetch(req('/api/v1/auth/me')),
    ])
    await vi.waitFor(() => {
      expect(refreshCalls).toBe(1)
    })
    releaseRefresh()
    const responses = await pending

    expect(refreshCalls).toBe(1)
    expect(responses.map((r) => r.status)).toEqual([200, 200, 200])
  })

  it('returns the original 401 when the refresh fails', async () => {
    const { fn, seen } = transport({
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/refresh': () => problem(401, 'unauthenticated'),
      'GET /api/v1/auth/me': () => problem(401, 'unauthenticated'),
    })

    const response = await createAuthFetch(ORIGIN, fn)(req('/api/v1/auth/me'))

    expect(response.status).toBe(401)
    expect(seen.filter((r) => r.path === '/api/v1/auth/me')).toHaveLength(1)
  })

  it('never refreshes after a failed sign in', async () => {
    const { fn, seen } = transport({
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/auth/login': () => problem(401, 'unauthenticated'),
    })

    const response = await createAuthFetch(ORIGIN, fn)(req('/api/v1/auth/login', 'POST'))

    expect(response.status).toBe(401)
    expect(seen.some((r) => r.path === '/api/v1/auth/refresh')).toBe(false)
  })
})
