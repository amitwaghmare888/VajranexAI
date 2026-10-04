import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'

import { Skeleton } from './skeleton'

interface StatCardProps {
  label: string
  /** The KPI value, already formatted. */
  value: ReactNode
  /** Change against the previous period, e.g. "+6 vs prev period", with its colour class. */
  delta?: { text: string; className?: string }
  /** Secondary line when there is no delta (e.g. why the value is empty). */
  hint?: string
  /** Slot for a small trend chart (80x24), bottom right. */
  sparkline?: ReactNode
  loading?: boolean
  className?: string
}

/** KPI card: label, large tabular value, optional delta and a sparkline slot. */
export function StatCard({
  label,
  value,
  delta,
  hint,
  sparkline,
  loading = false,
  className,
}: StatCardProps) {
  return (
    <section
      aria-label={label}
      aria-busy={loading || undefined}
      className={cn('flex min-h-29 flex-col rounded-xl border bg-card p-4', className)}
    >
      <p className="text-xs font-medium text-muted-foreground">{label}</p>
      {loading ? (
        <div className="mt-3 space-y-2">
          <Skeleton className="h-8 w-16" />
          <Skeleton className="h-4 w-28" />
        </div>
      ) : (
        <div className="mt-auto flex items-end justify-between gap-3 pt-3">
          {/* A delta stays on one line; a longer hint wraps in a narrow card (QA-09). */}
          <div className={delta ? 'shrink-0' : 'min-w-0'}>
            <p className="text-[28px] leading-none font-semibold tracking-tight tabular-nums">
              {value}
            </p>
            {delta ? (
              <p
                className={cn(
                  'mt-1.5 text-xs leading-none font-medium whitespace-nowrap tabular-nums',
                  delta.className ?? 'text-muted-foreground',
                )}
              >
                {delta.text}
              </p>
            ) : hint ? (
              <p className="mt-1.5 text-xs leading-snug text-muted-foreground">{hint}</p>
            ) : null}
          </div>
          {/* The sparkline gives up width before the delta wraps. */}
          {sparkline ? <div className="h-6 w-20 min-w-10 pb-0.5">{sparkline}</div> : null}
        </div>
      )}
    </section>
  )
}
