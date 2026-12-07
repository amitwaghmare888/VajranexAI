import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'

import { Skeleton } from './skeleton'

interface StatCardProps {
  label: string
  /** The KPI value, already formatted. */
  value: ReactNode
  /** Optional status indicator dot in the card header. */
  dotClassName?: string
  /** Change or contextual metric against the active window. */
  delta?: { text: string; className?: string }
  /** Secondary line when there is no delta (e.g. why the value is empty). */
  hint?: string
  /** Slot for a small trend chart (80x24), bottom right. */
  sparkline?: ReactNode
  loading?: boolean
  className?: string
}

/** KPI card: label, indicator dot, large tabular value, contextual metric and optional sparkline. */
export function StatCard({
  label,
  value,
  dotClassName,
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
      className={cn('dash-card flex min-h-29 flex-col p-5', className)}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium text-zinc-400">{label}</p>
        {dotClassName ? (
          <span aria-hidden className={cn('h-2 w-2 rounded-full', dotClassName)} />
        ) : null}
      </div>
      {loading ? (
        <div className="mt-3 space-y-2">
          <Skeleton className="h-8 w-16" />
          <Skeleton className="h-4 w-36" />
        </div>
      ) : (
        <div className="mt-auto flex items-end justify-between gap-3 pt-3">
          <div className={delta ? 'min-w-0' : 'min-w-0'}>
            <p className="font-mono text-[28px] leading-none font-semibold tracking-tight text-white tabular-nums">
              {value}
            </p>
            {delta ? (
              <p
                className={cn(
                  'mt-2 text-[11px] leading-none font-normal whitespace-nowrap tabular-nums',
                  delta.className ?? 'text-zinc-500',
                )}
              >
                {delta.text}
              </p>
            ) : hint ? (
              <p className="mt-2 text-[11px] leading-snug text-zinc-500 tabular-nums">{hint}</p>
            ) : null}
          </div>
          {sparkline ? <div className="h-6 w-20 min-w-10 pb-0.5">{sparkline}</div> : null}
        </div>
      )}
    </section>
  )
}
