import type { Severity } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

import { Tooltip, TooltipContent, TooltipTrigger } from './tooltip'

type Tone = 'accent' | Severity

const FILL: Record<Tone, string> = {
  accent: 'bg-primary',
  critical: 'bg-severity-critical',
  high: 'bg-severity-high',
  medium: 'bg-severity-medium',
  low: 'bg-severity-low',
}

interface ConfidenceBarProps {
  /** Confidence or probability, 0 to 1 (clamped). */
  value: number
  /** What is being measured, for screen readers (e.g. "Claim confidence"). */
  label: string
  /** Accent by default; a severity colour when the bar shows risk. */
  tone?: Tone
  /** Where the number comes from, shown on hover (DESIGN.md: every number has a source). */
  source?: string
  showValue?: boolean
  className?: string
}

/** 4px confidence bar with the value in monospace, always two decimals (0.93). */
export function ConfidenceBar({
  value,
  label,
  tone = 'accent',
  source,
  showValue = true,
  className,
}: ConfidenceBarProps) {
  const clamped = Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : 0
  const text = clamped.toFixed(2)
  const figure = (
    <span className="w-9 shrink-0 text-right font-mono text-xs text-foreground tabular-nums">
      {text}
    </span>
  )

  return (
    <div className={cn('flex min-w-24 items-center gap-2.5', className)}>
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={1}
        aria-valuenow={clamped}
        aria-valuetext={text}
        className="h-1 flex-1 overflow-hidden rounded-full bg-surface-3"
      >
        <div
          className={cn('h-full rounded-full', FILL[tone])}
          style={{ width: `${String(clamped * 100)}%` }}
        />
      </div>
      {showValue && source ? (
        <Tooltip>
          <TooltipTrigger asChild>
            <button
              type="button"
              className="cursor-help rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              aria-label={`${label}: ${text}. ${source}`}
            >
              {figure}
            </button>
          </TooltipTrigger>
          <TooltipContent>{source}</TooltipContent>
        </Tooltip>
      ) : showValue ? (
        figure
      ) : null}
    </div>
  )
}
