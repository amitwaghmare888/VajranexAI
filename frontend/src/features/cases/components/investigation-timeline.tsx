import { CircleAlert, CircleCheck, CircleDashed, LoaderCircle } from 'lucide-react'

import { cn } from '@/shared/lib/utils'

import type { InvestigationEvent, InvestigationRun } from '../types'

/** Pipeline nodes in order (backend app/orchestrator/build.py) with timeline labels. */
const PIPELINE_NODES: { id: string; label: string }[] = [
  { id: 'ingest', label: 'Evidence verified' },
  { id: 'agents', label: 'Specialist agents' },
  { id: 'kg_write', label: 'Knowledge graph' },
  { id: 'corroborate', label: 'Corroboration' },
  { id: 'classify_stage', label: 'Stage classified' },
  { id: 'predict_next', label: 'Next stage predicted' },
  { id: 'build_report', label: 'Report ready' },
]

type NodeState = 'pending' | 'running' | 'done' | 'failed'

interface NodeView {
  state: NodeState
  message: string | undefined
  seconds: number | undefined
}

function viewOf(events: InvestigationEvent[], node: string): NodeView {
  const mine = events.filter((event) => event.node === node)
  const started = mine.find((event) => event.status === 'started')
  const last = mine[mine.length - 1]
  const state: NodeState = !last
    ? 'pending'
    : last.status === 'succeeded'
      ? 'done'
      : last.status === 'failed'
        ? 'failed'
        : 'running'
  const seconds =
    started && last && last !== started
      ? (Date.parse(last.created_at) - Date.parse(started.created_at)) / 1000
      : undefined
  return { state, message: last && last !== started ? last.message : undefined, seconds }
}

const ICON: Record<NodeState, typeof CircleCheck> = {
  pending: CircleDashed,
  running: LoaderCircle,
  done: CircleCheck,
  failed: CircleAlert,
}

/** Live investigation checklist (Stitch "Investigation run"), fed by SSE events. */
export function InvestigationTimeline({
  run,
  events,
}: {
  run: InvestigationRun
  events: InvestigationEvent[]
}) {
  const final = events.find((event) => event.node === 'run' && event.status !== 'started')
  return (
    <div>
      <ol
        className="grid gap-x-6 sm:grid-cols-2"
        aria-label="Investigation steps"
        aria-live="polite"
      >
        {PIPELINE_NODES.map((node) => {
          const view = viewOf(events, node.id)
          const Icon = ICON[view.state]
          return (
            <li key={node.id} className="flex items-start gap-2.5 border-b py-2.5 text-sm">
              <Icon
                aria-hidden
                className={cn(
                  'mt-0.5 size-4 shrink-0',
                  view.state === 'done' && 'text-status-online',
                  view.state === 'running' && 'animate-spin text-primary',
                  view.state === 'failed' && 'text-destructive',
                  view.state === 'pending' && 'text-muted-foreground',
                )}
              />
              <div className="min-w-0 flex-1">
                <p className="flex justify-between gap-2">
                  <span>{node.label}</span>
                  {view.seconds !== undefined && (
                    <span className="font-mono text-xs text-muted-foreground tabular-nums">
                      {view.seconds.toFixed(1)}s
                    </span>
                  )}
                </p>
                {view.message && (
                  <p className="truncate text-xs text-muted-foreground" title={view.message}>
                    {view.message}
                  </p>
                )}
                <span className="sr-only">{view.state}</span>
              </div>
            </li>
          )
        })}
      </ol>
      <p className="mt-3 font-mono text-xs text-muted-foreground">
        {final
          ? final.message
          : run.status === 'queued'
            ? 'Queued, waiting for a free worker'
            : 'Running…'}
      </p>
    </div>
  )
}
