import type { InvestigationEvent } from '../types'
import { PIPELINE_NODES } from './pipeline'

export type StepState = 'queued' | 'running' | 'done' | 'failed'

export interface StepView {
  id: string
  label: string
  state: StepState
  /** The step's final message (done or failed). */
  message: string | undefined
  /** Measured by the backend on the final event; timestamps are never subtracted here. */
  durationMs: number | undefined
  /** Latest sub-progress while running, e.g. "Reading PDF (1/2)". */
  progress: string | undefined
}

export interface LiveStage {
  current: string | null
  reached: string[]
}

export interface PipelineView {
  steps: StepView[]
  /** The run's final event (succeeded or failed), once it arrived. */
  final: InvestigationEvent | undefined
  /** The latest `narrative` follow-up event. */
  narrative: InvestigationEvent | undefined
  /** Stage from classify_stage's final event, before the report exists. */
  stage: LiveStage | undefined
  /** Server time of the latest event: the run's last sign of progress. */
  lastActivity: string | undefined
}

/** Derive what the live pipeline shows from the run's events (replayed or live). */
export function pipelineView(events: InvestigationEvent[]): PipelineView {
  const runFinal = events.find((event) => event.node === 'run' && event.status !== 'started')
  // A run that failed without its step's own final event (a server restart) stopped that step.
  const runFailed = runFinal?.status === 'failed'
  const steps = PIPELINE_NODES.map(({ id, label }): StepView => {
    const mine = events.filter((event) => event.node === id)
    const last = mine.filter((event) => event.status !== 'progress').at(-1)
    const state: StepState = !last
      ? 'queued'
      : last.status === 'succeeded'
        ? 'done'
        : last.status === 'failed' || runFailed
          ? 'failed'
          : 'running'
    const final = state === 'done' || state === 'failed' ? last : undefined
    const latest = mine.filter((event) => event.status === 'progress').at(-1)
    return {
      id,
      label,
      state,
      message: final?.message,
      durationMs: final?.duration_ms ?? undefined,
      progress: state === 'running' && latest ? withCounts(latest) : undefined,
    }
  })
  return {
    steps,
    final: runFinal,
    narrative: events.filter((event) => event.node === 'narrative').at(-1),
    stage:
      events.find((event) => event.node === 'classify_stage' && event.stage)?.stage ?? undefined,
    lastActivity: events.at(-1)?.created_at,
  }
}

function withCounts(event: InvestigationEvent): string {
  if (event.total == null || event.done == null) return event.message
  return `${event.message} (${Math.min(event.done + 1, event.total)}/${event.total})`
}
