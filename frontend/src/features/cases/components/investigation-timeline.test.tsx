import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { InvestigationEvent, InvestigationRun } from '../types'
import { InvestigationTimeline } from './investigation-timeline'

const run: InvestigationRun = {
  id: 'run-1',
  case_id: 'case-1',
  status: 'succeeded',
  current_node: null,
  error: null,
  created_at: '2026-09-27T10:00:00Z',
  started_at: '2026-09-27T10:00:00Z',
  finished_at: '2026-09-27T10:01:12Z',
}

function event(
  seq: number,
  node: string,
  status: InvestigationEvent['status'],
  extra: Partial<InvestigationEvent> = {},
): InvestigationEvent {
  return { seq, node, status, message: `${node} ${status}`, created_at: run.created_at, ...extra }
}

describe('InvestigationTimeline', () => {
  it('shows the measured duration of each step and of the run', () => {
    const events = [
      event(1, 'run', 'started'),
      // A replayed naive timestamp next to a live UTC one must not change the duration.
      event(2, 'agents', 'started', { created_at: '2026-09-27T10:00:00.100000' }),
      event(3, 'agents', 'succeeded', { duration_ms: 19_812, created_at: '2026-09-27T10:00:19Z' }),
      event(4, 'ingest', 'started'),
      event(5, 'ingest', 'succeeded', { duration_ms: 850 }),
      event(6, 'run', 'succeeded', { message: 'Investigation complete', duration_ms: 72_000 }),
    ]
    render(<InvestigationTimeline run={run} events={events} />)

    expect(screen.getByText('19.8 s')).toBeInTheDocument()
    expect(screen.getByText('850 ms')).toBeInTheDocument()
    expect(screen.getByText('Investigation complete in 1 m 12 s')).toBeInTheDocument()
  })

  it('shows no duration while a step is running', () => {
    render(
      <InvestigationTimeline
        run={{ ...run, status: 'running' }}
        events={[event(1, 'run', 'started'), event(2, 'agents', 'started')]}
      />,
    )
    expect(screen.queryByText(/\d+(\.\d)? s$/)).not.toBeInTheDocument()
    expect(screen.getByText('Running…')).toBeInTheDocument()
  })
})
