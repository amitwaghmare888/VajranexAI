import { CLAIM_STATUS_LABEL, type ClaimStatus } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

const STYLE: Record<ClaimStatus, string> = {
  confirmed: 'border-transparent bg-claim-confirmed-bg text-claim-confirmed',
  inferred: 'border-claim-inferred/60 bg-transparent text-claim-inferred',
  context: 'border-border bg-surface-3 text-claim-context',
}

interface StatusChipProps {
  status: ClaimStatus
  className?: string
}

/**
 * Claim corroboration status: Confirmed (green tint), Inferred (indigo outline) or Context
 * (neutral). Sentence-case text keeps the status readable without colour.
 */
export function StatusChip({ status, className }: StatusChipProps) {
  return (
    <span
      data-status={status}
      className={cn(
        'inline-flex h-5 shrink-0 items-center rounded-md border px-1.5 text-xs font-medium whitespace-nowrap',
        STYLE[status],
        className,
      )}
    >
      {CLAIM_STATUS_LABEL[status]}
    </span>
  )
}
