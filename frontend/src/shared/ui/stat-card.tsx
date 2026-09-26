import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'

import { Skeleton } from './skeleton'

/** `good`/`bad` colour the delta by meaning (more high-risk cases is bad), not by sign. */
export type DeltaTone = 'good' | 'bad' | 'neutral'

const DELTA_TONE: Record<DeltaTone, string> = {
  good: 'text-severity-confirmed',
  bad: 'text-severity-high',
  neutral: 'text-muted-foreground',
}

interface StatCardProps {
  label: string
  /** The KPI value, already formatted. */
  value: ReactNode
  /** Change against the previous period, e.g. "+6 vs prev period". */
  delta?: { text: string; tone: DeltaTone }
  /** Secondary line when there is no delta (e.g. why the value is empty). */
  hint?: string
  /** Slot for a small trend chart, bottom right. */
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
      className={cn('flex min-h-[124px] flex-col rounded-xl border bg-card p-5', className)}
    >
      <p className="text-[13px] text-muted-foreground">{label}</p>
      {loading ? (
        <div className="mt-3 space-y-2">
          <Skeleton className="h-8 w-16" />
          <Skeleton className="h-4 w-28" />
        </div>
      ) : (
        <div className="mt-auto flex items-end justify-between gap-4 pt-3">
          <div className="min-w-0">
            <p className="text-[28px] leading-none font-semibold tracking-tight tabular-nums">
              {value}
            </p>
            {delta ? (
              <p className={cn('mt-2 text-[13px] tabular-nums', DELTA_TONE[delta.tone])}>
                {delta.text}
              </p>
            ) : hint ? (
              <p className="mt-2 text-[13px] text-muted-foreground">{hint}</p>
            ) : null}
          </div>
          {sparkline ? <div className="h-8 w-24 shrink-0">{sparkline}</div> : null}
        </div>
      )}
    </section>
  )
}
