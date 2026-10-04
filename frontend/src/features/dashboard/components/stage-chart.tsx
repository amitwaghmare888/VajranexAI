import { Link } from 'react-router'

import { STAGES, type StageInfo } from '@/shared/config/fraud'
import { plural as pluralOf } from '@/shared/lib/plural'
import { cn } from '@/shared/lib/utils'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

// Tallest bar in px; the 112px plot area leaves room for the count above it.
const BAR_MAX = 88

const plural = (count: number) => pluralOf(count, 'case')

/** Cases per current stage, S1 to S8, among cases active in the period. Bars scale to the
 * busiest stage (the earliest on a tie), which is highlighted and named in the caption; each
 * bar links to the Cases list filtered by its stage. */
export function StageChart({ counts }: { counts: Partial<Record<string, number>> }) {
  const values = STAGES.map((stage) => counts[stage.id] ?? 0)
  const max = Math.max(0, ...values)
  const total = values.reduce((sum, n) => sum + n, 0)
  const busiest = max > 0 ? STAGES[values.indexOf(max)] : undefined

  return (
    <section aria-labelledby="stage-chart-title" className="rounded-xl border bg-card p-4">
      <div className="flex items-baseline gap-2">
        <h2 id="stage-chart-title" className="text-base font-semibold">
          Cases by fraud stage
        </h2>
        <span className="text-[13px] text-muted-foreground tabular-nums">{plural(total)}</span>
      </div>
      <div className="relative mt-4">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-x-0 top-6 flex h-22 flex-col justify-between"
        >
          <div className="border-t border-border/60" />
          <div className="border-t border-border/60" />
          <div className="border-t border-border" />
        </div>
        <ol className="relative grid grid-cols-8 gap-3" aria-label="Cases per fraud stage">
          {STAGES.map((stage, index) => (
            <StageBar
              key={stage.id}
              stage={stage}
              count={values[index] ?? 0}
              max={max}
              total={total}
              top={stage === busiest}
            />
          ))}
        </ol>
      </div>
      <p className="mt-3 border-t border-border/60 pt-2.5 text-xs text-muted-foreground">
        {busiest ? (
          <>
            Most cases are at{' '}
            <span className="font-medium text-foreground">
              S{busiest.number} {busiest.label}
            </span>
          </>
        ) : (
          'No cases were active in this period.'
        )}
      </p>
    </section>
  )
}

interface StageBarProps {
  stage: StageInfo
  count: number
  max: number
  total: number
  top: boolean
}

function StageBar({ stage, count, max, total, top }: StageBarProps) {
  const height = count > 0 && max > 0 ? Math.max(2, Math.round((count / max) * BAR_MAX)) : 2
  const share = total > 0 ? Math.round((count / total) * 100) : 0
  const summary = `S${String(stage.number)} ${stage.label}: ${plural(count)}, ${String(share)}% of cases`
  return (
    <li className="min-w-0">
      <Tooltip>
        <TooltipTrigger asChild>
          <Link
            to={`/cases?stage=${stage.id}`}
            aria-label={`${summary}. Show these cases`}
            className="group flex flex-col items-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card"
          >
            <span className="flex h-28 w-full flex-col items-center justify-end">
              <span
                className={cn(
                  'mb-1 font-mono text-[11px] leading-none tabular-nums transition-colors',
                  top
                    ? 'font-semibold text-primary'
                    : 'text-tertiary group-hover:text-foreground group-focus-visible:text-foreground',
                )}
              >
                {count}
              </span>
              <span
                data-testid="stage-bar"
                style={{ height }}
                className={cn(
                  'block w-full origin-bottom animate-bar-grow rounded-t-sm transition-colors motion-reduce:animate-none',
                  top
                    ? 'bg-primary shadow-(--chart-glow)'
                    : count > 0
                      ? 'border-t border-border-strong bg-surface-3 group-hover:bg-border-strong'
                      : 'bg-border-strong',
                )}
              />
            </span>
            <span
              className={cn(
                'mt-1.5 font-mono text-[11px] leading-tight',
                top ? 'font-bold text-primary' : 'font-semibold text-muted-foreground',
              )}
            >
              S{stage.number}
            </span>
            <span
              className={cn(
                'w-full truncate text-center text-[11px] leading-tight',
                top ? 'font-medium text-foreground' : 'text-tertiary',
              )}
            >
              {stage.shortLabel}
            </span>
          </Link>
        </TooltipTrigger>
        <TooltipContent side="top">
          <span className="font-medium">
            S{stage.number} {stage.label}
          </span>
          <span className="font-mono tabular-nums">
            {plural(count)} · {share}%
          </span>
        </TooltipContent>
      </Tooltip>
    </li>
  )
}
