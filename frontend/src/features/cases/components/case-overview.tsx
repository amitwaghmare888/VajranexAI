import { LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { stageInfo } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

import { pipelineView } from '../lib/pipeline-state'
import type { CaseReport, InvestigationEvent, InvestigationRun } from '../types'
import { LifecycleTrack } from './lifecycle-track'
import { LivePipeline } from './live-pipeline'
import { Card, Identifiers, PredictedNext, TopClaims } from './overview-cards'

const FADE_IN = 'animate-in duration-200 ease-console fade-in'

/**
 * Case Overview for the latest run. While it is queued or running, the pipeline card streams
 * its steps, the lifecycle track fills in as soon as the stage is classified, and claims,
 * prediction and identifiers fade in when the report arrives. A previous report stays visible,
 * dimmed with an "Updating…" badge, until the new one replaces it.
 */
export function CaseOverview({
  run,
  report,
  events,
  onRetry,
  retrying,
}: {
  run: InvestigationRun
  /** Start the case again when the run looks stuck (editors only). */
  onRetry?: () => void
  retrying?: boolean
  /** Latest succeeded report of the case: this run's, or an earlier one. */
  report: CaseReport | null
  events: InvestigationEvent[]
}) {
  const view = pipelineView(events)
  const fresh = report?.run_id === run.id ? report : null
  const failed = run.status === 'failed' || view.final?.status === 'failed'
  const updating = !fresh && report !== null && !failed
  const shown = fresh ?? report
  const pending = failed ? 'No report: the investigation failed.' : 'Appears with the report.'

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card title="Investigation run" className="lg:col-span-3">
        <LivePipeline run={run} view={view} onRetry={onRetry} retrying={retrying} />
        {shown && (
          <p
            key={shown.narrative}
            className={cn(
              'mt-3 border-t pt-3 text-sm text-muted-foreground',
              FADE_IN,
              updating && 'opacity-50',
            )}
          >
            {shown.narrative}
          </p>
        )}
      </Card>
      <Card
        title="Fraud lifecycle"
        className="lg:col-span-3"
        aside={updating ? <UpdatingBadge /> : undefined}
      >
        <Lifecycle fresh={fresh} live={view.stage} previous={report} failed={failed} />
      </Card>
      <Card
        title="Top claims"
        // self-start: sized to its claims, not stretched to the right column (QA-26).
        className="lg:col-span-2 lg:row-span-2 lg:self-start"
        aside={
          shown &&
          shown.claims.length > 0 && (
            <Link to="?tab=claims" className="text-xs text-primary hover:underline">
              {shown.claims.length === 1 ? 'View the claim' : `All ${shown.claims.length} claims`}
            </Link>
          )
        }
      >
        <Dimmed report={shown} updating={updating} pending={pending}>
          {(r) => <TopClaims claims={r.claims} />}
        </Dimmed>
      </Card>
      <Card title="Predicted next stage">
        <Dimmed report={shown} updating={updating} pending={pending}>
          {(r) => <PredictedNext predictions={r.predicted_next} />}
        </Dimmed>
      </Card>
      <Card title="Identifiers found">
        <Dimmed report={shown} updating={updating} pending={pending}>
          {(r) => <Identifiers identifiers={r.identifiers} />}
        </Dimmed>
      </Card>
    </div>
  )
}

/** The lifecycle from this run's report, else its live stage event, else the previous report. */
function Lifecycle({
  fresh,
  live,
  previous,
  failed,
}: {
  fresh: CaseReport | null
  live: { current: string | null; reached: string[] } | undefined
  previous: CaseReport | null
  failed: boolean
}) {
  const source = fresh ? 'report' : live ? 'live' : previous ? 'previous' : 'waiting'
  const current = fresh?.current_stage?.id ?? (live ? live.current : previous?.current_stage?.id)
  const reached = fresh?.reached_stages ?? live?.reached ?? previous?.reached_stages ?? []
  const confidence = (fresh ?? (live ? null : previous))?.current_stage?.confidence
  return (
    <div className={cn(source === 'previous' && 'opacity-50 transition-opacity')}>
      <LifecycleTrack
        key={source}
        current={current}
        reached={reached}
        stages={(fresh ?? (live ? null : previous))?.stages ?? []}
        animate={source === 'live'}
      />
      <p className="mt-4 border-t pt-3 text-[13px] text-muted-foreground" aria-live="polite">
        {source === 'waiting' ? (
          failed ? (
            'No stage: the investigation failed.'
          ) : (
            'Waiting for stage classification'
          )
        ) : current ? (
          <>
            Current stage:{' '}
            <span className="text-foreground">{stageInfo(current)?.label ?? current}</span>
            {confidence !== undefined && (
              <>
                {' '}
                · confidence{' '}
                <span className="font-mono text-foreground">{confidence.toFixed(2)}</span>
              </>
            )}
          </>
        ) : (
          'No fraud stage reached.'
        )}
      </p>
    </div>
  )
}

function Dimmed({
  report,
  updating,
  pending,
  children,
}: {
  report: CaseReport | null
  updating: boolean
  pending: string
  children: (report: CaseReport) => ReactNode
}) {
  if (!report) return <p className="text-sm text-muted-foreground">{pending}</p>
  return (
    <div
      key={report.run_id}
      aria-busy={updating}
      className={cn(FADE_IN, updating && 'opacity-50 transition-opacity')}
    >
      {children(report)}
    </div>
  )
}

function UpdatingBadge() {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs text-muted-foreground">
      <LoaderCircle className="size-3 animate-spin text-primary" aria-hidden />
      Updating…
    </span>
  )
}
