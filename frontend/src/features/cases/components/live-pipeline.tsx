import {
  Bot,
  Check,
  FileText,
  Layers,
  LoaderCircle,
  type LucideIcon,
  Network,
  RotateCw,
  Scale,
  ShieldCheck,
  TrendingUp,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'

import { formatDuration } from '@/shared/lib/format-duration'
import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'

import { STALL_MS } from '../lib/pipeline'
import type { PipelineView, StepState, StepView } from '../lib/pipeline-state'
import type { InvestigationRun } from '../types'

const ICON: Record<string, LucideIcon> = {
  ingest: ShieldCheck,
  agents: Bot,
  kg_write: Network,
  corroborate: Scale,
  classify_stage: Layers,
  predict_next: TrendingUp,
  build_report: FileText,
}

const STATE_LABEL: Record<StepState, string> = {
  queued: 'queued',
  running: 'running',
  done: 'done',
  failed: 'failed',
}

/**
 * Live investigation pipeline (seven steps, fed by SSE): a horizontal stepper where the running
 * step has a pulsing ring and a flowing connector towards the next step, finished steps show a
 * check and their measured duration, and a failed step shows its message. Below it: the latest
 * activity, an elapsed timer while the run is going, and the narrative follow-up. A running
 * run with no event for `STALL_MS` shows "This run seems stuck" with Retry instead of the timer.
 */
export function LivePipeline({
  run,
  view,
  onRetry,
  retrying = false,
}: {
  run: InvestigationRun
  view: PipelineView
  /** Start the case again (editors only); the backend replaces a stalled run. */
  onRetry?: () => void
  retrying?: boolean
}) {
  const { steps, final, narrative } = view
  const running = steps.find((step) => step.state === 'running')
  const active = !final && (run.status === 'queued' || run.status === 'running')
  const now = useNow(active)
  const elapsed =
    active && run.started_at ? Math.max(0, now - Date.parse(run.started_at)) : undefined
  const since = view.lastActivity ?? run.started_at
  const stuck =
    active && run.status === 'running' && since != null && now - Date.parse(since) > STALL_MS
  return (
    <div>
      <ol className="grid grid-cols-7" aria-label="Investigation steps">
        {steps.map((step, index) => (
          <Step key={step.id} step={step} last={index === steps.length - 1} />
        ))}
      </ol>
      <div
        className="mt-4 flex items-center justify-between gap-4 border-t pt-3 font-mono text-xs text-muted-foreground"
        aria-live="polite"
      >
        <p className="min-w-0 truncate">
          {final
            ? final.duration_ms != null
              ? `${final.message} in ${formatDuration(final.duration_ms)}`
              : final.message
            : run.status === 'queued' && !running
              ? 'Queued, waiting for a free worker'
              : running
                ? `Running · step ${steps.indexOf(running) + 1} of ${steps.length}`
                : 'Running…'}
        </p>
        {stuck ? (
          <p role="status" className="flex shrink-0 items-center gap-3 font-sans text-foreground">
            This run seems stuck
            {onRetry && (
              <Button size="sm" variant="outline" disabled={retrying} onClick={onRetry}>
                <RotateCw className={cn(retrying && 'animate-spin')} aria-hidden />
                Retry
              </Button>
            )}
          </p>
        ) : (
          elapsed !== undefined && (
            <p className="shrink-0 tabular-nums">
              <span className="sr-only">Elapsed </span>
              {elapsed < 60_000 ? `${Math.floor(elapsed / 1000)} s` : formatDuration(elapsed)}
            </p>
          )
        )}
      </div>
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

function Step({ step, last }: { step: StepView; last: boolean }) {
  const Icon = ICON[step.id] ?? Check
  const { state } = step
  return (
    <li className="relative flex flex-col items-center px-1 text-center" title={step.message}>
      {!last && (
        <span
          aria-hidden
          className={cn(
            'absolute top-4 left-1/2 h-0.5 w-full -translate-y-1/2 bg-border transition-colors duration-200 ease-console',
            state === 'done' && 'bg-primary',
            state === 'running' && 'connector-flow bg-transparent',
          )}
        />
      )}
      <span
        className={cn(
          'relative z-10 flex size-8 items-center justify-center rounded-full border-2 bg-card transition-[background-color,border-color,color] duration-200 ease-console',
          state === 'queued' && 'border-border-strong text-muted-foreground',
          state === 'running' && 'border-primary text-primary',
          state === 'done' && 'border-primary bg-primary text-primary-foreground',
          state === 'failed' && 'border-destructive bg-destructive text-white',
        )}
      >
        {state === 'running' && (
          <span
            aria-hidden
            className="absolute -inset-0.5 animate-step-pulse rounded-full border-2 border-primary"
          />
        )}
        {state === 'done' ? (
          <Check className="size-4 animate-in duration-200 zoom-in-50" aria-hidden />
        ) : state === 'failed' ? (
          <X className="size-4 animate-in duration-200 zoom-in-50" aria-hidden />
        ) : (
          <Icon className="size-4" aria-hidden />
        )}
      </span>
      <span
        className={cn(
          'mt-2 text-xs',
          state === 'queued' ? 'text-muted-foreground' : 'font-medium text-foreground',
        )}
      >
        {step.label}
      </span>
      <span className="sr-only">{STATE_LABEL[state]}</span>
      {step.message && state === 'done' && <span className="sr-only">{step.message}</span>}
      {state === 'done' && step.durationMs !== undefined && (
        <span className="font-mono text-[11px] text-muted-foreground tabular-nums">
          {formatDuration(step.durationMs)}
        </span>
      )}
      {state === 'running' && step.progress && (
        <span className="line-clamp-2 animate-in text-[11px] text-muted-foreground fade-in">
          {step.progress}
        </span>
      )}
      {state === 'failed' && step.message && (
        <span className="line-clamp-3 text-[11px] text-destructive">{step.message}</span>
      )}
    </li>
  )
}

/** The current time in ms, ticking every second while `ticking`. */
function useNow(ticking: boolean): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!ticking) return
    const timer = setInterval(() => {
      setNow(Date.now())
    }, 1000)
    return () => {
      clearInterval(timer)
    }
  }, [ticking])
  return now
}
