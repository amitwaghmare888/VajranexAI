import { SEVERITY_LABEL, type Severity } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

const DOT: Record<Severity, string> = {
  critical: 'bg-severity-critical',
  high: 'bg-severity-high',
  medium: 'bg-severity-medium',
  low: 'bg-severity-low',
}

const TEXT: Record<Severity, string> = {
  critical: 'text-severity-critical',
  high: 'text-severity-high',
  medium: 'text-severity-medium',
  low: 'text-severity-low',
}

interface SeverityDotProps {
  severity: Severity
  /** Show the text label next to the dot (default). When hidden, it stays available to screen readers. */
  showLabel?: boolean
  className?: string
}

/** Risk or severity: a coloured dot plus a text label, so colour is never the only signal. */
export function SeverityDot({ severity, showLabel = true, className }: SeverityDotProps) {
  const label = SEVERITY_LABEL[severity]
  return (
    <span
      data-severity={severity}
      className={cn(
        'inline-flex items-center gap-1.5 text-[13px] font-medium',
        TEXT[severity],
        className,
      )}
    >
      <span aria-hidden className={cn('size-1.5 shrink-0 rounded-full', DOT[severity])} />
      <span className={showLabel ? undefined : 'sr-only'}>{label}</span>
    </span>
  )
}
