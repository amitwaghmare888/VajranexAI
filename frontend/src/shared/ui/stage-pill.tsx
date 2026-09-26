import { stageInfo, type StageNumber } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

interface StagePillProps {
  /** Stage number (6), code (`S6`) or backend id (`S6_ACCOUNT_TAKEOVER`). */
  stage: StageNumber | string
  /** `full`: "S6 · Account takeover" (default). `short`: "S6 · Takeover" for dense rows. */
  variant?: 'full' | 'short'
  /** Optional probability (0 to 1) shown after the label, e.g. a predicted next stage. */
  probability?: number
  /** Highlight as the case's current stage. */
  current?: boolean
  className?: string
}

/** Fraud lifecycle stage: the stage number in monospace, then its label. */
export function StagePill({
  stage,
  variant = 'full',
  probability,
  current = false,
  className,
}: StagePillProps) {
  const info = stageInfo(stage)
  const code = info ? `S${String(info.number)}` : String(stage)
  const label = info ? (variant === 'short' ? info.shortLabel : info.label) : 'Unknown stage'

  return (
    <span
      className={cn(
        'inline-flex h-[22px] max-w-full shrink-0 items-center gap-1.5 rounded-md border px-1.5 text-xs whitespace-nowrap',
        current
          ? 'border-primary/50 bg-primary-subtle text-foreground'
          : 'border-border bg-surface-2 text-foreground',
        className,
      )}
    >
      <span className="font-mono font-medium">{code}</span>
      <span aria-hidden className="text-tertiary">
        ·
      </span>
      <span className="truncate">{label}</span>
      {probability === undefined ? null : (
        <span className="ml-0.5 font-mono text-muted-foreground tabular-nums">
          {probability.toFixed(2)}
        </span>
      )}
    </span>
  )
}
