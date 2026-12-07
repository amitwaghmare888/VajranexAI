import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { stageInfo, toClaimStatus, toSeverity } from '@/shared/config/fraud'
import { formatDate, formatDateTime } from '@/shared/lib/format-date'
import { ConfidenceBar } from '@/shared/ui/confidence-bar'
import { HighlightedExcerpt } from '@/shared/ui/highlighted-excerpt'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'
import { StatusChip } from '@/shared/ui/status-chip'

import type { EntityProfile } from '../types'

type Cases = EntityProfile['cases']

export function Card({
  title,
  aside,
  children,
}: {
  title: string
  aside?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="rounded-xl border bg-card p-5" aria-label={title}>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="text-base font-semibold">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  )
}

function Quiet({ children }: { children: ReactNode }) {
  return <p className="text-sm text-muted-foreground">{children}</p>
}

/** The cases whose evidence mentions the entity, most recently seen first. */
export function CasesTable({ cases }: { cases: Cases }) {
  return (
    <table className="w-full text-sm">
      <thead className="text-xs text-muted-foreground">
        <tr className="h-8 text-left">
          <th className="w-1/2 font-medium">Case</th>
          <th className="font-medium">Risk</th>
          <th className="font-medium">Stage</th>
          <th className="text-right font-medium">Last seen</th>
        </tr>
      </thead>
      <tbody>
        {cases.map((item) => (
          <tr key={item.id} className="h-10 border-t hover:bg-surface-2">
            <td className="max-w-0 pr-3">
              <Link to={`/cases/${item.id}`} className="block truncate hover:text-primary">
                {item.title}
              </Link>
              <MonoText className="text-xs whitespace-nowrap text-muted-foreground">
                {item.reference}
              </MonoText>
            </td>
            <td>
              {item.risk_level ? <SeverityDot severity={toSeverity(item.risk_level)} /> : 'Unrated'}
            </td>
            <td>
              {item.current_stage && stageInfo(item.current_stage) ? (
                <StagePill stage={item.current_stage} variant="short" />
              ) : (
                'Not staged'
              )}
            </td>
            <td className="text-right font-mono text-xs text-muted-foreground tabular-nums">
              {formatDate(item.last_seen)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** Every answered threat-intelligence verdict, newest first. */
export function Verdicts({ verdicts }: { verdicts: EntityProfile['verdicts'] }) {
  if (verdicts.length === 0)
    return <Quiet>No threat-intelligence source has answered about it.</Quiet>
  return (
    <ul className="divide-y">
      {verdicts.map((v) => (
        <li key={`${v.source}-${v.checked_at}`} className="flex items-center gap-3 py-2 text-sm">
          <span className="min-w-0 flex-1 truncate">{v.source}</span>
          <span
            data-verdict={v.verdict}
            className="rounded px-1.5 text-xs font-medium capitalize ring-1 ring-border data-[verdict=malicious]:text-severity-critical data-[verdict=malicious]:ring-severity-critical/40 data-[verdict=suspicious]:text-severity-medium data-[verdict=suspicious]:ring-severity-medium/40"
          >
            {v.verdict}
          </span>
          <MonoText className="w-10 text-right text-xs tabular-nums">{v.score.toFixed(2)}</MonoText>
          <MonoText className="w-28 text-right text-xs text-muted-foreground">
            {formatDateTime(v.checked_at)}
          </MonoText>
        </li>
      ))}
    </ul>
  )
}

/** Claims of the latest runs that rest on the entity or name it. */
export function RelatedClaims({
  claims,
  cases,
}: {
  claims: EntityProfile['claims']
  cases: Cases
}) {
  if (claims.length === 0) return <Quiet>No claim rests on it yet.</Quiet>
  const reference = new Map(cases.map((c) => [c.id, c.reference]))
  return (
    <ul className="space-y-3">
      {claims.map((claim) => (
        <li key={claim.id} className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip status={toClaimStatus(claim.status)} />
            <SeverityDot severity={toSeverity(claim.severity)} />
            <Link
              to={`/cases/${claim.case_id}?tab=claims`}
              className="font-mono text-xs text-muted-foreground hover:text-primary"
            >
              {reference.get(claim.case_id) ?? 'Case'}
            </Link>
          </div>
          <p className="text-sm">{claim.statement}</p>
          <ConfidenceBar
            value={claim.confidence}
            label={`Confidence of: ${claim.statement}`}
            source="Noisy-OR over independent source families, capped at 0.97"
            className="max-w-xs"
          />
        </li>
      ))}
    </ul>
  )
}

/** Evidence excerpts naming the entity, with the evidence SHA-256. */
export function EvidenceExcerpts({
  evidence,
  cases,
}: {
  evidence: EntityProfile['evidence']
  cases: Cases
}) {
  if (evidence.length === 0) return <Quiet>No excerpt recorded.</Quiet>
  const reference = new Map(cases.map((c) => [c.id, c.reference]))
  return (
    <ul className="space-y-4">
      {evidence.map((item) => (
        <li key={item.artifact_id} className="space-y-1.5">
          <div className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
            <span>{item.evidence_name}</span>
            <MonoText>{reference.get(item.case_id) ?? ''}</MonoText>
            <MonoText>{formatDateTime(item.seen_at)}</MonoText>
          </div>
          <div className="rounded-lg border bg-surface-2 px-3 py-2">
            {item.excerpt ? (
              <HighlightedExcerpt excerpt={item.excerpt} />
            ) : (
              <Quiet>{item.evidence_name}</Quiet>
            )}
          </div>
          <MonoText
            className="block text-[11px] text-muted-foreground"
            title={item.evidence_sha256}
          >
            SHA-256 {item.evidence_sha256.slice(0, 8)}…{item.evidence_sha256.slice(-8)}
          </MonoText>
        </li>
      ))}
    </ul>
  )
}
