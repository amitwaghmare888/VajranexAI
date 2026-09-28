import { STAGES } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

/** Cases per current stage, S1 to S8; the busiest stage is highlighted and named. */
export function StageChart({ counts }: { counts: Partial<Record<string, number>> }) {
  const values = STAGES.map((stage) => counts[stage.id] ?? 0)
  const max = Math.max(0, ...values)
  const total = values.reduce((sum, n) => sum + n, 0)
  const busiest = max > 0 ? STAGES[values.indexOf(max)] : undefined

  return (
    <section aria-labelledby="stage-chart-title" className="rounded-xl border bg-card p-5">
      <div className="flex items-baseline gap-2">
        <h2 id="stage-chart-title" className="text-base font-semibold">
          Cases by fraud stage
        </h2>
        <span className="font-mono text-xs text-muted-foreground">
          {total} {total === 1 ? 'case' : 'cases'}
        </span>
      </div>
      <ol className="mt-6 grid grid-cols-8 gap-2" aria-label="Fraud lifecycle stages">
        {STAGES.map((stage, index) => {
          const count = values[index] ?? 0
          const top = stage === busiest
          return (
            <li key={stage.id} className="flex min-w-0 flex-col items-center gap-2">
              <span
                className={cn(
                  'font-mono text-xs tabular-nums',
                  top ? 'text-primary' : 'text-muted-foreground',
                )}
              >
                {count}
              </span>
              <div className="flex h-24 w-full items-end" aria-hidden>
                <div
                  className={cn('w-full rounded-sm', top ? 'bg-primary' : 'bg-surface-3')}
                  style={{ height: max ? `${String(Math.max(4, (count / max) * 100))}%` : '4px' }}
                />
              </div>
              <span className={cn('font-mono text-xs font-medium', top && 'text-primary')}>
                S{stage.number}
              </span>
              <span className="w-full truncate text-center text-[11px] text-muted-foreground">
                {stage.shortLabel}
              </span>
              <span className="sr-only">
                {stage.label}: {count} {count === 1 ? 'case' : 'cases'}
              </span>
            </li>
          )
        })}
      </ol>
      <p className="mt-5 border-t pt-4 text-[13px] text-muted-foreground">
        {busiest ? (
          <>
            Most cases are at{' '}
            <span className="font-medium text-foreground">
              S{busiest.number} {busiest.label}
            </span>
          </>
        ) : (
          'Stage counts appear after the first investigation.'
        )}
      </p>
    </section>
  )
}
