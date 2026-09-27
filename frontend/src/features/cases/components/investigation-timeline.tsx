import { CircleAlert, CircleCheck, CircleDashed, LoaderCircle } from 'lucide-react'

import { formatDuration } from '@/shared/lib/format-duration'
import { cn } from '@/shared/lib/utils'

import { PIPELINE_NODES } from '../lib/pipeline'
import type { InvestigationEvent, InvestigationRun } from '../types'

type NodeState = 'pending' | 'running' | 'done' | 'failed'

interface NodeView {
  state: NodeState
  message: string | undefined
  durationMs: number | undefined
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
  // The backend measures each node (duration_ms on its final event); timestamps are never
  // subtracted here.
  const durationMs = last && last !== started ? (last.duration_ms ?? undefined) : undefined
  return { state, message: last && last !== started ? last.message : undefined, durationMs }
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
  const narrative = events.filter((event) => event.node === 'narrative').at(-1)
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
                  {view.durationMs !== undefined && (
                    <span className="font-mono text-xs text-muted-foreground tabular-nums">
                      {formatDuration(view.durationMs)}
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
          ? final.duration_ms != null
            ? `${final.message} in ${formatDuration(final.duration_ms)}`
            : final.message
          : run.status === 'queued'
            ? 'Queued, waiting for a free worker'
            : 'Running…'}
      </p>
      {narrative && (
        <p className="mt-1 flex items-center gap-1.5 font-mono text-xs text-muted-foreground">
          {narrative.status === 'started' && (
            <LoaderCircle className="size-3 animate-spin text-primary" aria-hidden />
          )}
          {narrative.status === 'started'
            ? 'Writing the narrative…'
            : narrative.duration_ms != null
              ? `${narrative.message} in ${formatDuration(narrative.duration_ms)}`
              : narrative.message}
        </p>
      )}
    </div>
  )
}
