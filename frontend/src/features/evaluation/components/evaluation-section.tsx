import { FlaskConical, RotateCw } from 'lucide-react'

import { ApiError } from '@/shared/api/problem'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { MonoText } from '@/shared/ui/mono-text'
import { Skeleton } from '@/shared/ui/skeleton'

import { useEvaluation } from '../api'
import type { Evaluation } from '../types'
import { rate } from '../format'
import { RateBars } from './rate-bars'

const COLUMNS = [
  ['precision', 'Precision'],
  ['recall', 'Recall'],
  ['f1', 'F1'],
  ['accuracy', 'Accuracy'],
  ['current_stage_accuracy', 'Current stage'],
  ['reached_macro_f1', 'Stages macro F1'],
  ['next_top1', 'Next top-1'],
  ['next_top2', 'Next top-2'],
  ['confirmed_correct', 'Confirmed correct'],
  ['uci_f1', 'UCI F1'],
] as const
const TH = 'px-2 py-2 font-medium whitespace-nowrap'

/** Settings > Evaluation: the latest `just eval` results, read-only. */
export function EvaluationSection() {
  const evaluation = useEvaluation()
  if (evaluation.isPending) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading evaluation results">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }
  if (evaluation.isError) {
    if (evaluation.error instanceof ApiError && evaluation.error.status === 404) {
      return (
        <EmptyState
          icon={FlaskConical}
          title="No evaluation results yet"
          description="Results appear here after the evaluation has run on the server."
          actions={<MonoText className="text-sm">just eval</MonoText>}
        />
      )
    }
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The evaluation results could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={() => void evaluation.refetch()}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  return <Results data={evaluation.data} />
}

function Results({ data }: { data: Evaluation }) {
  const modes = data.headline.filter((row) => row.recall !== null)
  return (
    <div className="space-y-4">
      <section className="rounded-xl border bg-card" aria-labelledby="evaluation-title">
        <div className="border-b px-5 py-4">
          <h2 id="evaluation-title" className="text-base font-semibold">
            Evaluation
          </h2>
          <p className="text-[13px] text-muted-foreground">
            {`Hand-labelled ${data.split} split: ${String(data.messages)} synthetic messages (${String(data.scam)} scam, ${String(data.genuine)} genuine), seed ${String(data.seed)}. Offline: rules decision backend, no LLM, threat intelligence from fixtures. Scam means risk Medium or above; n/a means not measured or no denominator.`}
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted-foreground">
              <tr className="border-b">
                <th scope="col" className={`${TH} pl-5`}>
                  Mode or baseline
                </th>
                {COLUMNS.map(([key, label]) => (
                  <th key={key} scope="col" className={`${TH} text-right last:pr-5`}>
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.headline.map((row) => (
                <tr key={row.key}>
                  <th scope="row" className="px-5 py-2.5 text-left font-medium whitespace-nowrap">
                    {row.name}
                  </th>
                  {COLUMNS.map(([key]) => (
                    <td
                      key={key}
                      className="px-2 py-2.5 text-right font-mono text-xs tabular-nums last:pr-5"
                    >
                      {rate(row[key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t px-5 py-3 text-xs text-muted-foreground">
          {[
            data.sequences !== null &&
              `${String(data.sequences)} stage sequences (${String(data.prefixes)} prefixes)`,
            data.uci_test_messages !== null &&
              `UCI SMS Spam test part: ${String(data.uci_test_messages)} messages`,
            ...data.campaigns.map(
              (c) =>
                `Campaigns ${c.variant.toLowerCase()}: precision ${rate(c.precision)}, recall ${rate(c.recall)}`,
            ),
            data.latency_median_s !== null &&
              `Latency per investigation: median ${data.latency_median_s.toFixed(2)} s, p95 ${rate(data.latency_p95_s)} s`,
          ]
            .filter(Boolean)
            .join(' · ')}
        </p>
      </section>
      <div className="grid gap-4 lg:grid-cols-2">
        <RateBars
          title="Detection F1 by mode"
          rows={modes.map((r) => ({ label: r.name, value: r.f1 }))}
        />
        <RateBars
          title="Stage reached: recall per stage (full system)"
          rows={data.stages.map((s) => ({ label: s.stage.replaceAll('_', ' '), value: s.recall }))}
        />
        {data.next_stage.length > 0 ? (
          <RateBars
            title="Next stage: top-2 accuracy on sequence prefixes"
            rows={data.next_stage.map((n) => ({ label: n.name, value: n.top2 }))}
          />
        ) : null}
      </div>
      {data.notes.length > 0 ? (
        <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
          {data.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}
