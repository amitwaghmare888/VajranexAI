import type { ReactNode } from 'react'

import { toClaimStatus, toSeverity } from '@/shared/config/fraud'
import { plural } from '@/shared/lib/plural'
import { ConfidenceBar } from '@/shared/ui/confidence-bar'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'
import { StatusChip } from '@/shared/ui/status-chip'

import type { QuickCheckClaim } from '../types'

const CONFIDENCE_SOURCE =
  'Noisy-OR over independent source families, capped at 0.97 (corroboration engine).'
export const PREDICTION_SOURCE =
  'Transition prior from stages/config.yaml, adjusted by graph evidence.'
const STATUS_REASON = {
  confirmed: 'confirmed by independent sources',
  inferred: 'inferred from one kind of source',
  context: 'context, not a fraud signal on its own',
} as const

export function Block({ title, children }: { title: string; children: ReactNode }) {
  const id = `qc-${title.toLowerCase().replace(/\W+/g, '-')}`
  return (
    <section aria-labelledby={id} className="rounded-xl border bg-card p-4 sm:p-5">
      <h2 id={id} className="mb-3 text-sm font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

export function ClaimItem({ claim }: { claim: QuickCheckClaim }) {
  const status = toClaimStatus(claim.status)
  const excerpts = [...new Set(claim.support.flatMap((s) => (s.excerpt ? [s.excerpt] : [])))]
  return (
    <li className="space-y-1.5 py-3 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <StatusChip status={status} />
        <SeverityDot severity={toSeverity(claim.severity)} showLabel={false} />
        <span className="min-w-0 flex-1 text-sm font-medium">{claim.statement}</span>
      </div>
      <p className="text-xs text-muted-foreground">
        {STATUS_REASON[status]} · {plural(claim.independent_sources, 'independent source')}
      </p>
      {excerpts.length > 0 && (
        <p className="text-xs">
          <span className="text-muted-foreground">Words that raised it: </span>
          {excerpts.slice(0, 3).map((excerpt) => (
            <span key={excerpt} className="mr-1 rounded bg-primary-subtle px-1 break-words">
              “{excerpt}”
            </span>
          ))}
        </p>
      )}
      <ConfidenceBar
        value={claim.confidence}
        label="Claim confidence"
        source={CONFIDENCE_SOURCE}
        className="max-w-60"
      />
    </li>
  )
}

/** Placeholder while a check runs. */
export function QuickCheckResultSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Checking">
      <Skeleton className="h-32 w-full" />
      <Skeleton className="h-40 w-full" />
      <Skeleton className="h-28 w-full" />
    </div>
  )
}
