import type { ReactNode } from 'react'

import type { EvidenceItem } from '@/features/evidence'
import { STAGES } from '@/shared/config/fraud'

import { defang } from '../lib/display'
import { formatStamp } from '../lib/print-page'
import type { CaseReport, ReportIdentifier, ReportPrediction } from '../types'

/** A report section; its heading never ends a printed page on its own. */
export function PrintSection({ title, children }: { title: string; children: ReactNode }) {
  const id = `print-${title.toLowerCase().replace(/\W+/g, '-')}`
  return (
    <section aria-labelledby={id} className="print-section mt-6">
      <h2 id={id} className="print-heading mb-2 border-b pb-1 text-[12pt] font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

function stageStatus(report: CaseReport, id: string, next: ReportPrediction | undefined): string {
  if (report.current_stage?.id === id) {
    return `Current (confidence ${report.current_stage.confidence.toFixed(2)})`
  }
  if ((report.reached_stages as string[]).includes(id)) return 'Reached'
  if (next) return `Predicted next (probability ${next.probability.toFixed(2)})`
  return 'Not reached'
}

/** S1 to S8 with the current stage, reached stages and the two predicted next stages. */
export function PrintLifecycle({ report }: { report: CaseReport }) {
  const predicted = new Map<string, ReportPrediction>(report.predicted_next.map((p) => [p.id, p]))
  return (
    <PrintSection title="Fraud lifecycle">
      <table className="print-table">
        <thead>
          <tr>
            <th scope="col">Stage</th>
            <th scope="col">Status</th>
            <th scope="col">Why</th>
          </tr>
        </thead>
        <tbody>
          {STAGES.map((stage) => {
            const next = predicted.get(stage.id)
            const reasons = next?.because ?? report.stages?.find((s) => s.id === stage.id)?.reasons
            return (
              <tr
                key={stage.id}
                className={report.current_stage?.id === stage.id ? 'font-semibold' : undefined}
              >
                <td className="whitespace-nowrap">
                  <span className="font-mono">S{stage.number}</span> {stage.label}
                </td>
                <td className="whitespace-nowrap">{stageStatus(report, stage.id, next)}</td>
                <td>{(reasons ?? []).join('; ')}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="mt-2 text-[9pt] text-slate-600">
        Predicted next: {report.predicted_next.map((p) => p.name).join(' and ') || 'none'}. A
        prediction is an assessment based on the evidence, not a certainty.
      </p>
    </PrintSection>
  )
}

/** Identifiers: links and domains defanged, as on the Report tab. */
export function PrintIdentifiers({ identifiers }: { identifiers: ReportIdentifier[] }) {
  return (
    <PrintSection title="Identifiers">
      {identifiers.length === 0 ? (
        <p>No identifiers were found in the evidence.</p>
      ) : (
        <table className="print-table">
          <thead>
            <tr>
              <th scope="col">Type</th>
              <th scope="col">Identifier</th>
              <th scope="col">Other cases</th>
              <th scope="col">Threat intelligence</th>
            </tr>
          </thead>
          <tbody>
            {identifiers.map((item) => (
              <tr key={`${item.type}:${item.value}`}>
                <td>{item.type}</td>
                <td className="font-mono break-all">
                  {item.type === 'URL' || item.type === 'Domain' ? defang(item.value) : item.label}
                </td>
                <td>{item.other_case_ids?.length ?? 0}</td>
                <td>
                  {Object.entries(item.threat_intel ?? {})
                    .map(([source, verdict]) => `${source}: ${verdict}`)
                    .join(', ') || 'None flagged'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </PrintSection>
  )
}

/** Every evidence item with its full SHA-256 and when it was added. */
export function PrintEvidence({ items }: { items: EvidenceItem[] }) {
  const names = new Map(items.map((item) => [item.id, item.source_name]))
  return (
    <PrintSection title="Evidence">
      <table className="print-table">
        <thead>
          <tr>
            <th scope="col">Evidence</th>
            <th scope="col">Kind</th>
            <th scope="col">SHA-256</th>
            <th scope="col">Added</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td className="break-words">
                {item.source_name}
                {item.parent_evidence_id && (
                  <span className="block text-[8pt] text-slate-600">
                    derived from {names.get(item.parent_evidence_id) ?? 'another item'}
                  </span>
                )}
                {item.simulated && <span className="block text-[8pt]">simulated</span>}
              </td>
              <td>{item.kind}</td>
              <td className="font-mono text-[8pt] break-all">{item.sha256}</td>
              <td className="whitespace-nowrap">{formatStamp(item.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </PrintSection>
  )
}
