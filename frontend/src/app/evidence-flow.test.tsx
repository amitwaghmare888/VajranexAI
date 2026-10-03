import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { components } from '@/shared/api/schema'
import { demoAccount, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Schemas = components['schemas']

const CHAT = '12/09/2026, 10:15 - HR Priya: Hello\n12/09/2026, 10:16 - HR Priya: Fee bhejo\n'
const CHAT_SHA = 'placeholder'

const CASE = {
  id: 'case-1',
  reference: 'VX-2026-0007',
  title: 'Fake job offer',
  description: null,
  status: 'open',
  created_at: '2026-09-27T10:00:00Z',
  updated_at: '2026-09-27T10:00:00Z',
  risk_level: null,
  current_stage: null,
  current_stage_confidence: null,
  predicted_next: [],
  linked_case_count: 0,
  evidence_count: 2,
} satisfies Schemas['CaseOut']

function evidence(overrides: Partial<Schemas['EvidenceOut']>): Schemas['EvidenceOut'] {
  return {
    id: 'ev-1',
    case_id: CASE.id,
    kind: 'chat',
    source_name: 'WhatsApp Chat with HR Priya.txt',
    sha256: 'a8f3'.padEnd(60, '0') + '012b',
    size_bytes: 48_000,
    mime_type: 'text/plain',
    has_file: true,
    parent_evidence_id: null,
    meta: { origin: 'whatsapp' },
    simulated: false,
    occurred_at: '2026-09-12T04:45:00Z',
    created_at: '2026-09-27T10:00:00Z',
    ...overrides,
  }
}

/** XMLHttpRequest stand-in: reports progress, then answers with `response`. */
class FakeXhr {
  static sent: { url: string; headers: Record<string, string> }[] = []
  static response: (url: string) => { status: number; body: unknown } = () => ({
    status: 201,
    body: {},
  })
  upload: {
    onprogress:
      ((event: { lengthComputable: boolean; loaded: number; total: number }) => void) | null
  } = { onprogress: null }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  onabort: (() => void) | null = null
  withCredentials = false
  status = 0
  responseText = ''
  private url = ''
  private headers: Record<string, string> = {}
  open(_method: string, url: string) {
    this.url = url
  }
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }
  abort() {
    this.onabort?.()
  }
  send() {
    FakeXhr.sent.push({ url: this.url, headers: this.headers })
    this.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 100 })
    this.upload.onprogress?.({ lengthComputable: true, loaded: 100, total: 100 })
    const { status, body } = FakeXhr.response(this.url)
    this.status = status
    this.responseText = JSON.stringify(body)
    queueMicrotask(() => this.onload?.())
  }
}

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return router
}

const shell = {
  'GET /api/v1/auth/session': sessionOf(),
  'GET /health/ready': () => Response.json(readyBody),
  'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
}

afterEach(() => {
  vi.unstubAllGlobals()
  FakeXhr.sent = []
})

describe('New case with files', () => {
  it('hashes and types files locally, uploads them with progress, then starts the run', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)
    const chat = new File([CHAT], 'WhatsApp Chat.txt', { type: 'text/plain' })
    const exe = new File([new Uint8Array([0x4d, 0x5a, 0x90, 0, 3, 0, 0, 0])], 'invoice.pdf') // renamed executable
    let chatSha = CHAT_SHA
    FakeXhr.response = () => ({
      status: 201,
      body: { ...evidence({ sha256: chatSha }), duplicate: false, derived_count: 2 },
    })
    const { requests } = stubApi({
      ...shell,
      'POST /api/v1/cases': () => Response.json(CASE, { status: 201 }),
      [`POST /api/v1/cases/${CASE.id}/investigations`]: () =>
        Response.json({ id: 'run-1' }, { status: 202 }),
      [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
      [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([]),
    })
    const router = renderAt('/cases/new')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Case title'), 'Fake job offer')
    const empty = new File([], 'empty.txt', { type: 'text/plain' })
    await user.upload(screen.getByLabelText('Choose evidence files'), [chat, exe, empty])

    const files = within(screen.getByRole('list', { name: 'Files' }))
    expect(await files.findByText('Hashed')).toBeInTheDocument()
    expect(files.getByText('WhatsApp export')).toBeInTheDocument()
    expect(await files.findByText('Unsupported file type')).toBeInTheDocument()
    expect(await files.findByText('The file is empty')).toBeInTheDocument() // QA-16
    const hash = files.getByText(/^SHA-256 /)
    chatSha = hash.getAttribute('title') ?? ''
    expect(chatSha).toMatch(/^[0-9a-f]{64}$/)
    expect(screen.getByText(/valid item/)).toHaveTextContent('1 valid item')

    await user.click(screen.getByRole('button', { name: 'Run investigation' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/cases/${CASE.id}`)
    })
    expect(FakeXhr.sent).toHaveLength(1)
    expect(FakeXhr.sent[0]?.url).toContain(`/api/v1/cases/${CASE.id}/evidence/files`)
    expect(FakeXhr.sent[0]?.headers['X-CSRF-Token']).toBe('tok')
    const posts = requests.filter((r) => r.method === 'POST').map((r) => new URL(r.url).pathname)
    expect(posts).toEqual(['/api/v1/cases', `/api/v1/cases/${CASE.id}/investigations`])
  })
})

describe('Case evidence and timeline tabs', () => {
  const routesFor = (
    extra: Record<string, (request: Request) => Response | Promise<Response>>,
  ) => ({
    ...shell,
    [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
    [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([]),
    ...extra,
  })

  it('lists evidence with type, hash, derived messages and a download link', async () => {
    stubApi(
      routesFor({
        [`GET /api/v1/cases/${CASE.id}/evidence`]: () =>
          Response.json([
            evidence({}),
            evidence({ id: 'm1', kind: 'message', parent_evidence_id: 'ev-1', has_file: false }),
            evidence({ id: 'm2', kind: 'message', parent_evidence_id: 'ev-1', has_file: false }),
            evidence({
              id: 'u1',
              kind: 'url',
              source_name: 'http://technova-careers.in/apply',
              sha256: 'b'.repeat(64),
              has_file: false,
              occurred_at: null,
            }),
          ]),
      }),
    )

    renderAt(`/cases/${CASE.id}?tab=evidence`)

    const list = within(await screen.findByRole('list', { name: 'Evidence items' }))
    expect(list.getAllByRole('listitem')).toHaveLength(2)
    expect(list.getByText(/2 messages/)).toBeInTheDocument()
    expect(list.getByText('hxxp://technova-careers[.]in/apply')).toBeInTheDocument()
    expect(list.getByText('SHA-256 a8f30000…0000012b')).toBeInTheDocument()
    expect(
      list.getByRole('link', { name: 'Download WhatsApp Chat with HR Priya.txt' }),
    ).toHaveAttribute('href', expect.stringContaining('/evidence/ev-1/file'))
    expect(screen.getByRole('heading', { name: 'Add evidence' })).toBeInTheDocument()
  })

  it('simulates SIM swap events for an editor and labels them Simulated', async () => {
    const telecom = evidence({
      id: 't1',
      kind: 'telecom_event',
      source_name: 'Simulated: SIM serial changed',
      has_file: false,
      simulated: true,
      meta: { simulated: true },
    })
    let added = false
    let sent: unknown = null
    stubApi(
      routesFor({
        [`GET /api/v1/cases/${CASE.id}/evidence`]: () => Response.json(added ? [telecom] : []),
        [`POST /api/v1/cases/${CASE.id}/evidence/telecom-simulation`]: async (request) => {
          sent = await request.json()
          added = true
          return Response.json([telecom], { status: 201 })
        },
      }),
    )
    renderAt(`/cases/${CASE.id}?tab=evidence`)
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText("Victim's phone number"), '+91 98123 45678')
    await user.click(screen.getByRole('button', { name: 'Simulate SIM swap events' }))

    const list = within(await screen.findByRole('list', { name: 'Evidence items' }))
    expect(list.getByText('Simulated')).toBeInTheDocument()
    expect(list.getByText('Telecom event')).toBeInTheDocument()
    expect(sent).toEqual({ phone: '+91 98123 45678' })
  })

  it('does not offer the simulation to a viewer', async () => {
    stubApi({
      ...routesFor({ [`GET /api/v1/cases/${CASE.id}/evidence`]: () => Response.json([]) }),
      'GET /api/v1/auth/session': sessionOf({ ...demoAccount, role: 'viewer' }),
    })
    renderAt(`/cases/${CASE.id}?tab=evidence`)

    expect(await screen.findByText('No evidence yet')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Simulate SIM swap events' })).toBeNull()
  })

  it('shows evidence in the order it happened with stage pills', async () => {
    const item = (overrides: Partial<Schemas['TimelineItemOut']>): Schemas['TimelineItemOut'] => ({
      evidence_id: 'm1',
      kind: 'message',
      source_name: 'HR Priya, message 1',
      occurred_at: '2026-09-12T04:45:00Z',
      time_source: 'message',
      sender: 'HR Priya',
      excerpt: 'Hello dear',
      media: null,
      parent_evidence_id: 'ev-1',
      stage_hints: [],
      simulated: false,
      ...overrides,
    })
    stubApi(
      routesFor({
        [`GET /api/v1/cases/${CASE.id}/timeline`]: () =>
          Response.json([
            item({}),
            item({
              evidence_id: 'm2',
              occurred_at: '2026-09-13T03:35:00Z',
              excerpt: 'Registration fee 1999 bhejo',
              stage_hints: [
                { stage: 'S7_FINANCIAL_EXPLOITATION', reason: 'Asks for money (Hinglish).' },
              ],
            }),
            item({
              evidence_id: 'p1',
              kind: 'text',
              sender: null,
              source_name: 'Pasted text',
              time_source: 'added',
              occurred_at: '2026-09-27T10:00:00Z',
              excerpt: '<b>not html</b>',
            }),
          ]),
      }),
    )

    renderAt(`/cases/${CASE.id}?tab=timeline`)

    expect(await screen.findByText('Registration fee 1999 bhejo')).toBeInTheDocument()
    expect(screen.getAllByRole('region', { name: /2026/ })).toHaveLength(3) // three days
    expect(screen.getByText('Payment')).toBeInTheDocument()
    expect(screen.getByText('added to the case')).toBeInTheDocument()
    expect(screen.getByText('<b>not html</b>')).toBeInTheDocument() // rendered as text
  })
})
