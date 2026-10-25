import { ShieldAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import { toEntityKind, toSeverity, type Severity } from '@/shared/config/fraud'
import { plural } from '@/shared/lib/plural'
import { cn } from '@/shared/lib/utils'
import { ConfidenceBar } from '@/shared/ui/confidence-bar'
import { EntityChip } from '@/shared/ui/entity-chip'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'

import type { QuickCheckResult } from '../types'
import { Block, ClaimItem, PREDICTION_SOURCE } from './result-parts'

/** The verdict in plain language, by risk level (risk comes from claim severities). */
const VERDICT: Record<Severity, { title: string; advice: string; tone: string }> = {
  critical: {
    title: 'Very likely a scam',
    advice: 'Do not pay, do not share OTPs or passwords, and do not open the links.',
    tone: 'border-severity-critical/50 bg-severity-critical/10',
  },
  high: {
    title: 'Likely a scam',
    advice: 'Do not pay or share personal details until you verify the sender independently.',
    tone: 'border-severity-high/50 bg-severity-high/10',
  },
  medium: {
    title: 'Suspicious',
    advice: 'Some warning signs. Verify the sender through an official channel before acting.',
    tone: 'border-severity-medium/50 bg-severity-medium/10',
  },
  low: {
    title: 'No strong fraud signals',
    advice: 'Nothing clearly fraudulent was found. Stay careful with payment and OTP requests.',
    tone: 'border-border bg-surface-2',
  },
}
/**
 * The Quick Check answer in plain language: verdict, watchlist hits, reasons, stage now and
 * the two likely next stages, identifiers (masked or defanged by the server), what to do, and
 * the limits of this check. Evidence words are rendered as text, never as HTML.
 */
export function QuickCheckResultView({
  result,
  actions,
}: {
  result: QuickCheckResult
  actions?: ReactNode
}) {
  const risk = toSeverity(result.risk_level)
  const verdict = VERDICT[risk]
  return (
    <div className="space-y-4" aria-live="polite">
      <section aria-label="Verdict" className={cn('rounded-xl border p-4 sm:p-5', verdict.tone)}>
        <div className="flex flex-wrap items-center gap-2">
          <SeverityDot severity={risk} />
          <span className="text-xs text-muted-foreground">risk</span>
        </div>
        <p className="mt-2 text-xl font-semibold">{verdict.title}</p>
        <p className="mt-1 text-sm">{verdict.advice}</p>
        {actions && <div className="mt-4 flex flex-wrap gap-2">{actions}</div>}
      </section>

      {result.watchlist_matches.length > 0 && (
        <section
          role="alert"
          className="flex gap-3 rounded-xl border border-severity-critical/50 bg-card p-4"
        >
          <ShieldAlert className="mt-0.5 size-4 shrink-0 text-severity-critical" aria-hidden />
          <div className="min-w-0 space-y-1.5 text-sm">
            <p className="font-medium">On your workspace watchlist</p>
            <ul className="flex flex-wrap gap-2">
              {result.watchlist_matches.map((hit) => (
                <li key={`${hit.type}:${hit.safe_value}`} className="flex items-center gap-1.5">
                  <EntityChip
                    type={toEntityKind(hit.type, hit.safe_value)}
                    value={hit.safe_value}
                  />
                  <span className="text-xs text-muted-foreground">marked {hit.status}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      <Block title="Why">
        {result.claims.length === 0 ? (
          <p className="text-sm text-muted-foreground">No source raised a fraud signal.</p>
        ) : (
          <ul className="divide-y">
            {result.claims.map((claim) => (
              <ClaimItem key={claim.statement} claim={claim} />
            ))}
          </ul>
        )}
      </Block>

      <Block title="Where this is in the fraud lifecycle">
        {result.current_stage ? (
          <div className="space-y-3 text-sm">
            <p className="flex flex-wrap items-center gap-2">
              <span className="text-muted-foreground">Now:</span>
              <StagePill stage={result.current_stage.id} current />
            </p>
            <div className="space-y-2">
              <p className="text-muted-foreground">What usually comes next:</p>
              {result.predicted_next.map((next) => (
                <div key={next.id} className="space-y-1.5 rounded-lg border p-3">
                  <div className="flex items-center justify-between gap-2">
                    <StagePill stage={next.id} />
                    <span className="font-mono text-xs tabular-nums">
                      {next.probability.toFixed(2)}
                    </span>
                  </div>
                  <ConfidenceBar
                    value={next.probability}
                    label={`Probability of ${next.name}`}
                    source={PREDICTION_SOURCE}
                    showValue={false}
                  />
                </div>
              ))}
              <p className="text-xs text-muted-foreground">
                An assessment based on the text, not a certainty.
              </p>
            </div>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            The text does not place this at a fraud stage.
          </p>
        )}
      </Block>

      <Block title="Identifiers found">
        {result.identifiers.length === 0 ? (
          <p className="text-sm text-muted-foreground">No phone numbers, links or accounts.</p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {result.identifiers.map((item) => (
              <li
                key={`${item.type}:${item.safe_value}`}
                className="flex min-w-0 items-center gap-1.5"
              >
                <EntityChip
                  type={toEntityKind(item.type, item.safe_value)}
                  value={item.safe_value}
                  threatIntel={item.threat_intel}
                />
                {item.other_case_count > 0 && (
                  <span className="text-xs text-muted-foreground">
                    in {plural(item.other_case_count, 'other case')}
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </Block>

      <Block title="What to do">
        <ol className="list-decimal space-y-1.5 pl-5 text-sm">
          {result.recommended_actions.map((action) => (
            <li key={action}>{action}</li>
          ))}
        </ol>
        <p className="mt-3 text-sm font-medium">Lost money? Call 1930 immediately.</p>
      </Block>

      <details className="rounded-xl border bg-card p-4 text-sm sm:p-5">
        <summary className="cursor-pointer font-medium select-none">About this check</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px] text-muted-foreground">
          <li>
            Nothing was saved: no case, graph entry or claim. Only an audit entry without the text.
          </li>
          {result.limitations.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </details>
    </div>
  )
}
