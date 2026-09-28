import { Link } from 'react-router'

import { pipelineLabel, pipelineProgress } from '@/features/cases'
import { MonoText } from '@/shared/ui/mono-text'

import type { RunningInvestigation } from '../types'

/** Queued and running investigations with their pipeline step and progress. */
export function LiveInvestigations({ runs }: { runs: RunningInvestigation[] }) {
  return (
    <section aria-labelledby="live-title" className="rounded-xl border bg-card p-5">
      <div className="flex items-baseline gap-2">
        <span
          aria-hidden
          className={
            runs.length
              ? 'size-2 rounded-full bg-status-online'
              : 'size-2 rounded-full bg-surface-3'
          }
        />
        <h2 id="live-title" className="text-base font-semibold">
          Live investigations
        </h2>
        <span className="font-mono text-xs text-muted-foreground">{runs.length} running</span>
      </div>
      {runs.length === 0 ? (
        <p className="mt-3 text-[13px] text-muted-foreground">
          No investigation is running. Runs started from a case appear here with their progress.
        </p>
      ) : (
        <ul className="mt-4 grid gap-3 md:grid-cols-2">
          {runs.map((run) => {
            const percent = Math.round(pipelineProgress(run.current_node) * 100)
            const step =
              run.status === 'queued' ? 'Queued' : (pipelineLabel(run.current_node) ?? 'Starting')
            return (
              <li key={run.run_id} className="relative rounded-lg border bg-surface-2 p-3">
                <div className="flex items-baseline justify-between gap-2 text-[13px]">
                  <Link
                    to={`/cases/${run.case_id}`}
                    className="min-w-0 truncate font-medium outline-none after:absolute after:inset-0 focus-visible:underline"
                  >
                    {step}: {run.title}
                  </Link>
                  <span className="font-mono text-xs text-muted-foreground tabular-nums">
                    {percent}%
                  </span>
                </div>
                <MonoText className="text-xs text-muted-foreground">{run.reference}</MonoText>
                <div
                  role="progressbar"
                  aria-label={`Progress of ${run.reference}`}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={percent}
                  className="mt-2 h-1 overflow-hidden rounded-full bg-surface-3"
                >
                  <div
                    className="h-full rounded-full bg-primary transition-[width] duration-200"
                    style={{ width: `${String(percent)}%` }}
                  />
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
