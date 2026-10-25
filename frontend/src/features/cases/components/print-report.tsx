import { ArrowLeft, Printer, RotateCw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { useMe } from '@/features/auth'
import { useCaseEvidence } from '@/features/evidence'
import { plural } from '@/shared/lib/plural'
import { Button } from '@/shared/ui/button'
import { Skeleton } from '@/shared/ui/skeleton'

import { useCase, useCaseClaims, useCaseReport } from '../api'
import { useLightTheme } from '../hooks/use-light-theme'
import { PRINT_DISCLAIMER, formatStamp, pageRules } from '../lib/print-page'
import { PrintClaims } from './print-claims'
import {
  PrintEvidence,
  PrintIdentifiers,
  PrintLifecycle,
  PrintSection,
} from './print-report-sections'

/**
 * Print-optimised case report (light, A4): summary and risk, narrative, lifecycle, every claim
 * with its evidence chain, identifiers, recommended actions, evidence with SHA-256 and the
 * limitations. With `autoPrint` the browser print dialog opens once everything has loaded.
 */
export function PrintReport({ caseId, autoPrint }: { caseId: string; autoPrint: boolean }) {
  useLightTheme()
  const caseQuery = useCase(caseId)
  const report = useCaseReport(caseId)
  const claims = useCaseClaims(caseId)
  const evidence = useCaseEvidence(caseId)
  const { data: account } = useMe()
  const [generatedAt] = useState(() => new Date().toISOString())
  const printed = useRef(false)
  const queries = [caseQuery, report, claims, evidence]
  const ready = queries.every((q) => q.isSuccess)

  const reference = caseQuery.data?.reference
  useEffect(() => {
    // The browser offers the title as the PDF file name.
    if (reference) document.title = `${reference} report · VAJRANEX AI`
  }, [reference])

  useEffect(() => {
    if (!ready || !autoPrint || printed.current) return
    printed.current = true
    void document.fonts.ready.then(() => {
      window.print()
    })
  }, [ready, autoPrint])

  if (queries.some((q) => q.isError) || (report.isSuccess && report.data === null)) {
    return (
      <main className="mx-auto max-w-[210mm] p-8 text-sm">
        <p role="alert" className="font-medium">
          {report.data === null
            ? 'There is no report yet. Run an investigation first.'
            : 'The report could not be loaded.'}
        </p>
        <div className="mt-3 flex gap-2">
          <Button
            variant="outline"
            onClick={() => {
              queries.forEach((q) => void q.refetch())
            }}
          >
            <RotateCw aria-hidden />
            Retry
          </Button>
          <Button asChild variant="outline">
            <Link to={`/cases/${caseId}?tab=report`}>Back to the case</Link>
          </Button>
        </div>
      </main>
    )
  }
  if (!ready || !report.data) {
    return (
      <main
        className="mx-auto max-w-[210mm] space-y-4 p-8"
        aria-busy="true"
        aria-label="Loading report"
      >
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </main>
    )
  }
  const item = caseQuery.data
  const data = report.data
  return (
    <main className="print-report mx-auto max-w-[210mm] bg-white px-8 py-6 text-[10pt] text-slate-900 print:max-w-none print:p-0">
      <style>
        {pageRules({
          reference: item?.reference ?? '',
          generatedAt,
          user: account?.name ?? 'unknown',
        })}
      </style>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-2 print:hidden">
        <Button asChild variant="outline" size="sm">
          <Link to={`/cases/${caseId}?tab=report`}>
            <ArrowLeft aria-hidden />
            Back to the case
          </Link>
        </Button>
        <p className="text-xs text-slate-600">Choose “Save as PDF” in the print dialog.</p>
        <Button
          size="sm"
          onClick={() => {
            window.print()
          }}
        >
          <Printer aria-hidden />
          Print or save as PDF
        </Button>
      </div>

      <header className="border-b-2 border-slate-900 pb-3">
        <p className="text-[8pt] font-semibold tracking-wider text-slate-600 uppercase">
          VAJRANEX AI · Case report
        </p>
        <h1 className="mt-1 text-[18pt] leading-tight font-semibold">{item?.title}</h1>
        <p className="mt-1 font-mono text-[9pt] text-slate-700">
          {item?.reference} · generated {formatStamp(generatedAt)} by {account?.name ?? 'unknown'}
        </p>
      </header>

      <PrintSection title="Case summary and risk">
        <dl className="grid grid-cols-[38mm_1fr] gap-x-4 gap-y-1">
          <dt className="text-slate-600">Risk level</dt>
          <dd className="font-semibold">{data.risk_level}</dd>
          <dt className="text-slate-600">Current stage</dt>
          <dd>
            {data.current_stage
              ? `${data.current_stage.name} (${data.current_stage.confidence.toFixed(2)})`
              : 'None reached'}
          </dd>
          <dt className="text-slate-600">Case opened</dt>
          <dd>{item ? formatStamp(item.created_at) : ''}</dd>
          <dt className="text-slate-600">Investigation</dt>
          <dd>
            Run <span className="font-mono">{data.run_id}</span>, {formatStamp(data.generated_at)}
          </dd>
          <dt className="text-slate-600">Evidence</dt>
          <dd>{item ? plural(item.evidence_count, 'item') : ''}</dd>
        </dl>
        {data.risk_rationale.length > 0 && (
          <ul className="mt-2 list-disc pl-5">
            {data.risk_rationale.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        )}
      </PrintSection>

      <PrintSection title="Narrative">
        <p className="leading-relaxed whitespace-pre-line">{data.narrative}</p>
        <p className="mt-1 text-[8pt] text-slate-600">
          {data.narrative_source === 'llm'
            ? `Written by ${data.narrative_model ?? 'the LLM'} from the structured findings, fact-checked.`
            : 'Template narrative built from the structured findings.'}
        </p>
      </PrintSection>

      <PrintLifecycle report={data} />
      <PrintClaims claims={claims.data ?? []} />
      <PrintIdentifiers identifiers={data.identifiers} />

      <PrintSection title="Recommended actions">
        <ol className="list-decimal space-y-1 pl-5">
          {data.recommended_actions.map((action) => (
            <li key={action}>{action}</li>
          ))}
        </ol>
        <p className="mt-2 font-medium">Lost money? Call 1930 immediately.</p>
      </PrintSection>

      <PrintEvidence items={evidence.data ?? []} />

      <PrintSection title="Limitations">
        <ul className="list-disc space-y-1 pl-5">
          {data.limitations.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </PrintSection>

      <footer className="mt-8 border-t pt-2 text-[8pt] text-slate-600">{PRINT_DISCLAIMER}.</footer>
    </main>
  )
}
