import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { entityPath } from '@/shared/lib/entity-path'
import { plural } from '@/shared/lib/plural'
import { cn } from '@/shared/lib/utils'
import { ConfidenceBar } from '@/shared/ui/confidence-bar'
import { EntityChip } from '@/shared/ui/entity-chip'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'
import { StatusChip } from '@/shared/ui/status-chip'

import { defang, toClaimStatus, toEntityKind, toSeverity } from '../lib/display'
import type { ReportClaim, ReportIdentifier, ReportPrediction } from '../types'

export function Card({
  title,
  aside,
  children,
  className,
}: {
  title: string
  aside?: ReactNode
  children: ReactNode
  className?: string
}) {
  const id = `card-${title.toLowerCase().replace(/\W+/g, '-')}`
  return (
    <section aria-labelledby={id} className={cn('rounded-xl border bg-card p-5', className)}>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 id={id} className="text-base font-semibold">
          {title}
        </h2>
        {aside}
      </div>
      {children}
    </section>
  )
}

const CONFIDENCE_SOURCE =
  'Noisy-OR over independent source families, capped at 0.97 (corroboration engine).'

export function TopClaims({ claims, limit = 4 }: { claims: ReportClaim[]; limit?: number }) {
  if (claims.length === 0) {
    return <p className="text-sm text-muted-foreground">No claims: no source raised a signal.</p>
  }
  return (
    <ul className="divide-y">
      {claims.slice(0, limit).map((claim) => {
        const families = new Set(claim.support.map((support) => support.family)).size
        return (
          <li key={claim.id} className="flex flex-wrap items-center gap-3 py-2.5 text-sm">
            <StatusChip status={toClaimStatus(claim.status)} />
            <SeverityDot severity={toSeverity(claim.severity)} showLabel={false} />
            <span className="min-w-[200px] flex-1">{claim.statement}</span>
            <ConfidenceBar
              value={claim.confidence}
              label="Claim confidence"
              source={CONFIDENCE_SOURCE}
              className="w-40"
            />
            <span className="w-16 text-right font-mono text-xs text-muted-foreground">
              {families} {families === 1 ? 'source' : 'sources'}
            </span>
          </li>
        )
      })}
    </ul>
  )
}

const PREDICTION_SOURCE = 'Transition prior from stages/config.yaml, adjusted by graph evidence.'

export function PredictedNext({ predictions }: { predictions: ReportPrediction[] }) {
  if (predictions.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No prediction: the evidence does not place the case at a fraud stage yet.
      </p>
    )
  }
  const reasons = predictions[0]?.because ?? []
  return (
    <div className="space-y-3">
      {predictions.map((prediction) => (
        <div key={prediction.id} className="rounded-lg border p-3">
          <div className="flex items-center justify-between gap-2">
            <StagePill stage={prediction.id} />
            <span className="font-mono text-sm tabular-nums">
              {prediction.probability.toFixed(2)}
            </span>
          </div>
          <ConfidenceBar
            value={prediction.probability}
            label={`Probability of ${prediction.name}`}
            source={PREDICTION_SOURCE}
            showValue={false}
            className="mt-2"
          />
        </div>
      ))}
      {reasons.length > 0 && (
        <div>
          <p className="text-xs font-medium text-muted-foreground">Why</p>
          <ul className="mt-1.5 flex flex-wrap gap-1.5">
            {reasons.map((reason) => (
              <li key={reason} className="rounded-md border bg-surface-2 px-2 py-0.5 text-xs">
                {reason}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="text-xs text-muted-foreground">
        An assessment based on evidence, not a certainty.
      </p>
    </div>
  )
}

export function Identifiers({ identifiers }: { identifiers: ReportIdentifier[] }) {
  if (identifiers.length === 0) {
    return <p className="text-sm text-muted-foreground">No identifiers found in the evidence.</p>
  }
  return (
    <ul className="flex flex-wrap gap-2">
      {identifiers.map((item) => {
        const shown =
          item.type === 'URL' || item.type === 'Domain' ? defang(item.value) : item.label
        const others = item.other_case_ids?.length ?? 0
        return (
          <li key={`${item.type}:${item.value}`} className="flex min-w-0 items-center gap-1.5">
            <EntityChip
              type={toEntityKind(item.type, item.value)}
              value={shown}
              threatIntel={item.threat_intel}
            />
            {others > 0 && (
              <Link
                to={entityPath(`${item.type}:${item.value}`)}
                className="rounded-sm text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              >
                also in {plural(others, 'other case')}
              </Link>
            )}
          </li>
        )
      })}
    </ul>
  )
}
