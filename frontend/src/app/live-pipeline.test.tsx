import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { readyBody, sessionOf, stubApi } from '@/test/fake-api'
import { FakeEventSource, lastEventSource } from '@/test/fake-event-source'

import type { CaseReport, CaseSummary, StageId } from '@/features/cases'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

const CASE: CaseSummary = {
  id: 'case-10',
  reference: 'VX-2026-0010',
  title: 'Crypto profit message',
  description: null,
  status: 'open',
  created_at: '2026-09-28T10:00:00Z',
  updated_at: '2026-09-28T10:00:00Z',
  risk_level: null,
  current_stage: null,
  current_stage_confidence: null,
  predicted_next: [],
  linked_case_count: 0,
  evidence_count: 1,
}

const run = (id: string, status: string) => ({
  id,
  case_id: CASE.id,
  status,
  current_node: null,
  error: null,
  created_at: '2026-09-28T10:00:00Z',
  started_at: status === 'queued' ? null : '2026-09-28T10:00:01Z',
  finished_at: null,
})

const REACHED: StageId[] = [
  'S1_INITIAL_CONTACT',
  'S2_SOCIAL_ENGINEERING',
  'S7_FINANCIAL_EXPLOITATION',
]

function report(runId: string, claim: string, narrative: string): CaseReport {
  return {
    case_id: CASE.id,
    run_id: runId,
    generated_at: '2026-09-28T10:00:05Z',
    risk_level: 'HIGH',
    risk_rationale: [],
    current_stage: {
      id: 'S7_FINANCIAL_EXPLOITATION',
      name: 'Financial exploitation',
      confidence: 0.52,
      artifact_ids: [],
      reached: true,
    },
    reached_stages: REACHED,
    predicted_next: [
      {
        id: 'S8_MONEY_MOVEMENT',
        name: 'Money movement',
        probability: 0.7,
        because: ['A payment was requested'],
      },
    ],
    claims: [
      {
        id: `claim-${runId}`,
        statement: claim,
        status: 'INFERRED',
        severity: 'HIGH',
        confidence: 0.9,
        stage: 'S7_FINANCIAL_EXPLOITATION',
        mitre_ids: [],
        support: [],
      },
    ],
    identifiers: [
      {
        type: 'Domain',
        value: 'bitprofit-india.xyz',
        label: 'bitprofit-india.xyz',
        other_case_ids: [],
      },
    ],
    entities_summary: {},
    recommended_actions: [],
    limitations: [],
    narrative,
    narrative_source: 'template',
    narrative_model: null,
    narrative_pending: false,
  }
}

/** A case whose runs and report the test changes as the stream goes on. */
function stubCase(
  initial: { runs: unknown[]; report: CaseReport | null },
  extra: (state: { runs: unknown[] }) => Parameters<typeof stubApi>[0] = () => ({}),
) {
  const state = { ...initial }
  const api = stubApi({
    ...extra(state),
    'GET /api/v1/auth/session': sessionOf(),
    'GET /health/ready': () => Response.json(readyBody),
    [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
    [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json(state.runs),
    [`GET /api/v1/cases/${CASE.id}/report`]: () =>
      state.report
        ? Response.json(state.report)
        : Response.json({ code: 'not_found' }, { status: 404 }),
  })
  return { state, api }
}

function renderCase() {
  const router = createMemoryRouter(routes, { initialEntries: [`/cases/${CASE.id}`] })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
}

function stepState(label: string): string {
  const steps = screen.getByRole('list', { name: 'Investigation steps' })
  const item = within(steps).getByText(label).closest('li')
  if (!item) throw new Error(`no step ${label}`)
  return item.textContent
}

function reachedCount(): number {
  const track = screen.getByRole('list', { name: 'Fraud lifecycle' })
  return within(track).queryAllByText(/^(reached|current stage)$/).length
}

function reduceMotion(reduce: boolean) {
  vi.spyOn(window, 'matchMedia').mockImplementation(
    (query: string) =>
      ({
        matches: reduce && query.includes('prefers-reduced-motion'),
        media: query,
        onchange: null,
        addListener: () => undefined,
        removeListener: () => undefined,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
      }) as MediaQueryList,
  )
}

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('Live pipeline', () => {
  it('streams steps, progress, the stage, the report and the narrative', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    const { state, api } = stubCase({ runs: [run('run-1', 'running')], report: null })
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-09-28T10:00:13.400Z')) // 12.4 s after the run started

    renderCase()

    // After the first load: the header and the pipeline, no skeleton.
    expect(await screen.findByRole('list', { name: 'Investigation steps' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: CASE.title })).toBeInTheDocument()
    expect(screen.queryByLabelText('Loading case')).not.toBeInTheDocument()
    expect(screen.getByText('Waiting for stage classification')).toBeInTheDocument()
    expect(screen.getByText('12 s')).toBeInTheDocument() // elapsed, whole seconds
    expect(screen.getAllByText('Appears with the report.')).toHaveLength(3)

    const source = lastEventSource()
    act(() => {
      source.emit(1, 'run', 'started', 'Investigation started')
      source.emit(2, 'ingest', 'started', 'Verifying evidence hashes')
      source.emit(3, 'ingest', 'succeeded', 'Verified 1 evidence item against their SHA-256', 15)
      source.emit(4, 'agents', 'started', 'Analysing evidence')
      source.emit(5, 'agents', 'progress', 'Scanning text', { done: 0, total: 1 })
    })
    expect(await screen.findByText('Scanning text (1/1)')).toBeInTheDocument()
    expect(stepState('Evidence verified')).toContain('done')
    expect(stepState('Evidence verified')).toContain('15 ms')
    expect(stepState('Specialist agents')).toContain('running')
    expect(stepState('Knowledge graph')).toContain('queued')
    expect(screen.getByText('Running · step 2 of 7')).toBeInTheDocument()

    act(() => {
      source.emit(6, 'agents', 'progress', 'Checking 1 link: VirusTotal, Google Safe Browsing')
    })
    expect(
      await screen.findByText('Checking 1 link: VirusTotal, Google Safe Browsing'),
    ).toBeInTheDocument()
    expect(screen.queryByText('Scanning text (1/1)')).not.toBeInTheDocument()

    act(() => {
      source.emit(7, 'agents', 'succeeded', '2 finding(s)', 1700)
      source.emit(8, 'classify_stage', 'started', 'Classifying')
      source.emit(9, 'classify_stage', 'succeeded', 'Current stage: Financial exploitation', {
        duration_ms: 12,
        stage: { current: 'S7_FINANCIAL_EXPLOITATION', reached: REACHED },
      })
    })
    // The stages fill one after another before the report exists, then the current one rings.
    expect(await screen.findByText('Financial exploitation')).toBeInTheDocument()
    expect(reachedCount()).toBeLessThan(REACHED.length)
    await waitFor(() => {
      expect(reachedCount()).toBe(REACHED.length)
    })
    expect(screen.queryByText('Waiting for stage classification')).not.toBeInTheDocument()

    state.runs = [{ ...run('run-1', 'succeeded'), finished_at: '2026-09-28T10:00:05Z' }]
    state.report = report('run-1', 'Message requests a payment or fee', 'Template summary.')
    act(() => {
      source.emit(10, 'build_report', 'succeeded', 'Risk high', 9)
      source.emit(11, 'narrative', 'started', 'Writing the narrative')
      source.emit(12, 'run', 'succeeded', 'Investigation complete', 1940)
    })
    // Claims, prediction and identifiers fade in with the report.
    expect(await screen.findByText('Message requests a payment or fee')).toBeInTheDocument()
    expect(screen.getByText('A payment was requested')).toBeInTheDocument()
    expect(screen.getByText('Template summary.')).toBeInTheDocument()
    expect(screen.getByText('Investigation complete in 1.9 s')).toBeInTheDocument()
    // A run can match the watchlist: the bell is refreshed on the final event (the refetch
    // after the invalidation is asynchronous).
    await waitFor(() => {
      const bellLoads = api.requests.filter((r) => r.url.endsWith('/api/v1/notifications'))
      expect(bellLoads.length).toBeGreaterThanOrEqual(2)
    })
    expect(screen.queryByText('12 s')).not.toBeInTheDocument()
    expect(screen.getByText('Writing the narrative…')).toBeInTheDocument()

    state.report = report('run-1', 'Message requests a payment or fee', 'LLM summary.')
    act(() => {
      source.emit(13, 'narrative', 'succeeded', 'Narrative written by fake-model', 1200)
    })
    // The narrative line updates in place.
    expect(await screen.findByText('LLM summary.')).toBeInTheDocument()
    expect(screen.queryByText('Template summary.')).not.toBeInTheDocument()
    expect(source.closed).toBe(true)
  })

  it('fills every reached stage at once under reduced motion', async () => {
    reduceMotion(true)
    vi.stubGlobal('EventSource', FakeEventSource)
    stubCase({ runs: [run('run-1', 'running')], report: null })

    renderCase()
    await screen.findByRole('list', { name: 'Investigation steps' })
    const source = lastEventSource()
    act(() => {
      source.emit(1, 'run', 'started', 'Investigation started')
      source.emit(2, 'classify_stage', 'succeeded', 'Current stage', {
        stage: { current: 'S7_FINANCIAL_EXPLOITATION', reached: REACHED },
      })
    })

    expect(await screen.findByText('Financial exploitation')).toBeInTheDocument()
    expect(reachedCount()).toBe(REACHED.length)
  })

  it('shows the failed step with its message and no report', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    stubCase({ runs: [run('run-1', 'running')], report: null })

    renderCase()
    await screen.findByRole('list', { name: 'Investigation steps' })
    const source = lastEventSource()
    act(() => {
      source.emit(1, 'run', 'started', 'Investigation started')
      source.emit(2, 'ingest', 'started', 'Verifying')
      source.emit(3, 'ingest', 'failed', 'Evidence ev-1 does not match its SHA-256', 20)
      source.emit(4, 'run', 'failed', 'Failed (ValidationFailed)', 40)
    })

    expect(await screen.findByText('Evidence ev-1 does not match its SHA-256')).toBeInTheDocument()
    expect(stepState('Evidence verified')).toContain('failed')
    expect(stepState('Specialist agents')).toContain('queued')
    expect(screen.getByText('Failed (ValidationFailed) in 40 ms')).toBeInTheDocument()
    expect(screen.getByText('No stage: the investigation failed.')).toBeInTheDocument()
    expect(screen.getAllByText('No report: the investigation failed.')).toHaveLength(3)
  })

  it('stops the running step when the run fails without it (server restart)', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    stubCase({ runs: [run('run-1', 'running')], report: null })

    renderCase()
    await screen.findByRole('list', { name: 'Investigation steps' })
    const source = lastEventSource()
    act(() => {
      source.emit(1, 'run', 'started', 'Investigation started')
      source.emit(2, 'agents', 'started', 'Running specialist agents')
      source.emit(3, 'agents', 'progress', 'Waiting for LLM extraction')
      source.emit(4, 'run', 'failed', 'Interrupted by a server restart')
    })

    expect(await screen.findByText('Interrupted by a server restart')).toBeInTheDocument()
    expect(stepState('Specialist agents')).toContain('failed')
    expect(screen.queryByText('Waiting for LLM extraction')).not.toBeInTheDocument()
  })

  it('keeps the previous results dimmed while a re-run updates them', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    const previous = report('run-1', 'Old claim from the first run', 'Old summary.')
    const { state } = stubCase({
      runs: [run('run-2', 'running'), { ...run('run-1', 'succeeded') }],
      report: previous,
    })

    renderCase()

    const old = await screen.findByText('Old claim from the first run')
    expect(screen.getByText('Updating…')).toBeInTheDocument()
    expect(old.closest('[aria-busy="true"]')).not.toBeNull()
    expect(lastEventSource().url).toContain('/investigations/run-2/events')

    state.runs = [run('run-2', 'succeeded'), run('run-1', 'succeeded')]
    state.report = report('run-2', 'New claim from the re-run', 'New summary.')
    act(() => {
      lastEventSource().emit(1, 'run', 'succeeded', 'Investigation complete', 1500)
    })

    expect(await screen.findByText('New claim from the re-run')).toBeInTheDocument()
    expect(screen.queryByText('Old claim from the first run')).not.toBeInTheDocument()
    expect(screen.queryByText('Updating…')).not.toBeInTheDocument()
  })

  it('offers Retry instead of an endless timer when a running run goes quiet', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    const retried = run('run-2', 'queued')
    stubCase({ runs: [run('run-1', 'running')], report: null }, (state) => ({
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      [`POST /api/v1/cases/${CASE.id}/investigations`]: () => {
        state.runs = [retried, { ...run('run-1', 'failed'), error: 'Stalled' }]
        return Response.json(retried, { status: 202 })
      },
    }))
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-09-28T10:00:40Z')) // 39 s after the start: not yet stuck

    renderCase()
    await screen.findByRole('list', { name: 'Investigation steps' })
    expect(screen.getByText('39 s')).toBeInTheDocument()
    expect(screen.queryByText('This run seems stuck')).not.toBeInTheDocument()

    vi.setSystemTime(new Date('2026-09-28T10:01:02Z')) // 61 s without an event
    expect(
      await screen.findByText('This run seems stuck', {}, { timeout: 2000 }),
    ).toBeInTheDocument()
    expect(screen.queryByText('61 s')).not.toBeInTheDocument()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Retry' }))

    expect(await screen.findByText('Queued, waiting for a free worker')).toBeInTheDocument()
    expect(screen.queryByText('This run seems stuck')).not.toBeInTheDocument()
    expect(lastEventSource().url).toContain('/investigations/run-2/events')
  })

  it('opens a new case directly on its live pipeline', async () => {
    vi.stubGlobal('EventSource', FakeEventSource)
    const queued = run('run-1', 'queued')
    stubApi({
      'GET /api/v1/auth/session': sessionOf(),
      'GET /health/ready': () => Response.json(readyBody),
      'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
      'POST /api/v1/cases': () => Response.json({ ...CASE, evidence_count: 0 }, { status: 201 }),
      [`POST /api/v1/cases/${CASE.id}/evidence`]: () => Response.json({}, { status: 201 }),
      [`POST /api/v1/cases/${CASE.id}/investigations`]: () =>
        Response.json(queued, { status: 202 }),
      // The case page must not wait for these: the new case is already in the cache.
      [`GET /api/v1/cases/${CASE.id}`]: () => new Promise<Response>(() => undefined),
      [`GET /api/v1/cases/${CASE.id}/investigations`]: () => new Promise<Response>(() => undefined),
    })
    const router = createMemoryRouter(routes, { initialEntries: ['/cases/new'] })
    render(
      <AppProviders queryClient={createQueryClient()}>
        <RouterProvider router={router} />
      </AppProviders>,
    )
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Case title'), CASE.title)
    await user.type(screen.getByLabelText('Evidence text'), 'Earn 3% daily profit')
    await user.click(screen.getByRole('button', { name: 'Run investigation' }))

    expect(await screen.findByRole('list', { name: 'Investigation steps' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(`/cases/${CASE.id}`)
    expect(screen.queryByLabelText('Loading case')).not.toBeInTheDocument()
    expect(screen.getByText('Queued, waiting for a free worker')).toBeInTheDocument()
    expect(screen.getByText('1 evidence item', { exact: false })).toBeInTheDocument()
  })
})
