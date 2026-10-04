import { RotateCw, ShieldQuestion } from 'lucide-react'
import { useState } from 'react'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { ConfidenceBar } from '@/shared/ui/confidence-bar'
import { EmptyState } from '@/shared/ui/empty-state'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'
import { StatusChip } from '@/shared/ui/status-chip'

import { useCaseClaims } from '../api'
import { toClaimStatus, toSeverity } from '../lib/display'
import type { CaseClaim } from '../types'
import { ClaimDetail } from './claim-detail'

const STATUSES = ['CONFIRMED', 'INFERRED', 'CONTEXT'] as const
const SEVERITIES = ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as const
type SeverityFilter = (typeof SEVERITIES)[number]
const CONFIDENCE_SOURCE =
  'Noisy-OR over independent source families, capped at 0.97 (corroboration engine).'

/** Claims tab (Stitch `case_workspace_claims`): claims by status with a severity filter,
 * and the selected claim's corroboration chain. */
export function ClaimsTab({
  caseId,
  canGiveFeedback,
}: {
  caseId: string
  canGiveFeedback: boolean
}) {
  const claims = useCaseClaims(caseId)
  const [severity, setSeverity] = useState<SeverityFilter>('ALL')
  const [selectedId, setSelectedId] = useState<string | null>(null)

  if (claims.isPending) {
    return (
      <div className="grid gap-4 lg:grid-cols-2" aria-busy="true" aria-label="Loading claims">
        <Skeleton className="h-80 w-full" />
        <Skeleton className="h-80 w-full" />
      </div>
    )
  }
  if (claims.isError) {
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The claims could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={() => void claims.refetch()}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  if (claims.data.length === 0) {
    return (
      <EmptyState
        icon={ShieldQuestion}
        title="No claims"
        description="No source raised a signal in the latest investigation."
      />
    )
  }
  const shown = claims.data.filter((c) => severity === 'ALL' || c.severity === severity)
  const selected = claims.data.find((c) => c.id === selectedId) ?? shown[0] ?? claims.data[0]
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section className="rounded-xl border bg-card p-5" aria-labelledby="claims-title">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="claims-title" className="text-base font-semibold">
            Claims{' '}
            <span className="font-mono text-xs text-muted-foreground">
              {claims.data.length} total
            </span>
          </h2>
          <div role="group" aria-label="Severity" className="flex rounded-lg border p-0.5 text-xs">
            {SEVERITIES.map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={severity === value}
                onClick={() => {
                  setSeverity(value)
                }}
                className={cn(
                  'rounded-md px-2.5 py-1 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
                  severity === value ? 'bg-surface-3 font-medium' : 'text-muted-foreground',
                )}
              >
                {value === 'ALL'
                  ? 'All severities'
                  : value.charAt(0) + value.slice(1).toLowerCase()}
              </button>
            ))}
          </div>
        </div>
        {shown.length === 0 && (
          <p className="mt-4 text-sm text-muted-foreground">No claims of this severity.</p>
        )}
        {STATUSES.map((status) => {
          const group = shown.filter((c) => c.status === status)
          if (group.length === 0) return null
          return (
            <div key={status} className="mt-4">
              <h3 className="text-xs font-medium text-muted-foreground">
                {status} · {group.length}
              </h3>
              <ul className="mt-2 space-y-2" aria-label={`${status.toLowerCase()} claims`}>
                {group.map((claim) => (
                  <ClaimRow
                    key={claim.id}
                    claim={claim}
                    active={claim.id === selected?.id}
                    onSelect={() => {
                      setSelectedId(claim.id)
                    }}
                  />
                ))}
              </ul>
            </div>
          )
        })}
      </section>
      {selected && (
        <ClaimDetail caseId={caseId} claim={selected} canGiveFeedback={canGiveFeedback} />
      )}
    </div>
  )
}

function ClaimRow({
  claim,
  active,
  onSelect,
}: {
  claim: CaseClaim
  active: boolean
  onSelect: () => void
}) {
  return (
    <li
      className={cn(
        'flex flex-wrap items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors duration-150 hover:bg-surface-2',
        active && 'bg-surface-2',
      )}
    >
      <button
        type="button"
        aria-current={active ? 'true' : undefined}
        onClick={onSelect}
        className="flex min-w-[220px] flex-1 items-center gap-3 rounded-md text-left focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
      >
        <StatusChip status={toClaimStatus(claim.status)} />
        <SeverityDot severity={toSeverity(claim.severity)} showLabel={false} />
        <span className="flex-1 break-words">{claim.statement}</span>
        {claim.feedback && (
          // The investigator's verdict, visible without opening the claim (QA-24).
          <span
            title={`${claim.feedback.verdict === 'confirmed' ? 'Confirmed' : 'Rejected'} by ${claim.feedback.user_name}`}
            className="shrink-0 rounded-md border px-1.5 py-px text-xs text-muted-foreground"
          >
            {claim.feedback.verdict === 'confirmed' ? 'Confirmed' : 'Rejected'}
          </span>
        )}
      </button>
      <ConfidenceBar
        value={claim.confidence}
        label="Claim confidence"
        source={CONFIDENCE_SOURCE}
        className="w-32"
      />
      {claim.mitre_ids[0] && (
        <MonoText className="rounded-md border px-1.5 py-px text-xs text-muted-foreground">
          {claim.mitre_ids[0]}
        </MonoText>
      )}
    </li>
  )
}
