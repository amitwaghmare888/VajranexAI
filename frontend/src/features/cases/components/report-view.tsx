import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'
import { StatusChip } from '@/shared/ui/status-chip'

import { formatDateTime, toClaimStatus, toSeverity } from '../lib/display'
import type { CaseReport } from '../types'
import { Card, Identifiers, PredictedNext } from './overview-cards'

/**
 * The explainable report. Evidence excerpts are rendered as text, never as HTML (scam
 * messages can carry markup).
 */
export function ReportView({ report }: { report: CaseReport }) {
  return (
    <div className="mx-auto max-w-300 space-y-4">
      <Card
        title="Summary"
        aside={
          <span className="text-xs text-muted-foreground">
            {report.narrative_pending
              ? 'Template summary; the LLM narrative is being written'
              : report.narrative_source === 'llm'
                ? `Written by ${report.narrative_model ?? 'the LLM'} from the facts below, fact-checked`
                : 'Template summary (LLM off or not used)'}
          </span>
        }
      >
        <div className="flex items-center gap-3">
          <span className="text-sm text-muted-foreground">Risk</span>
          <SeverityDot severity={toSeverity(report.risk_level)} />
          {report.current_stage && <StagePill stage={report.current_stage.id} current />}
        </div>
        <p
          className="mt-3 text-sm leading-relaxed whitespace-pre-line"
          aria-live="polite"
          aria-busy={report.narrative_pending}
        >
          {report.narrative}
        </p>
        {report.risk_rationale.length > 0 && (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-[13px] text-muted-foreground">
            {report.risk_rationale.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        )}
        <p className="mt-3 font-mono text-xs text-muted-foreground">
          Generated {formatDateTime(report.generated_at)} · run {report.run_id.slice(0, 8)}
        </p>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Predicted next stage">
          <PredictedNext predictions={report.predicted_next} />
        </Card>
        <Card title="Recommended actions">
          <ol className="list-decimal space-y-1.5 pl-5 text-sm">
            {report.recommended_actions.map((action) => (
              <li key={action}>{action}</li>
            ))}
          </ol>
          <p className="mt-3 text-sm font-medium">Lost money? Call 1930 immediately.</p>
        </Card>
      </div>

      <Card title="Claims and their evidence">
        <ul className="divide-y">
          {report.claims.map((claim) => (
            <li key={claim.id} className="py-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <StatusChip status={toClaimStatus(claim.status)} />
                <SeverityDot severity={toSeverity(claim.severity)} showLabel={false} />
                <span className="font-medium">{claim.statement}</span>
                <span className="ml-auto font-mono text-xs tabular-nums">
                  {claim.confidence.toFixed(2)}
                </span>
                {claim.mitre_ids.map((id) => (
                  <MonoText key={id} className="rounded-md border px-1.5 text-xs">
                    {id}
                  </MonoText>
                ))}
              </div>
              <ul className="mt-2 space-y-1 border-l pl-3">
                {claim.support.map((support) => (
                  <li key={support.artifact_id} className="text-xs text-muted-foreground">
                    <span className="font-mono">{support.tool}</span> · {support.family}
                    {support.excerpt && (
                      <span className="ml-1 rounded bg-primary-subtle px-1 text-foreground">
                        {support.excerpt}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Identifiers">
          <Identifiers identifiers={report.identifiers} />
        </Card>
        <Card title="Limitations">
          <ul className="list-disc space-y-1 pl-5 text-[13px] text-muted-foreground">
            {report.limitations.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  )
}
