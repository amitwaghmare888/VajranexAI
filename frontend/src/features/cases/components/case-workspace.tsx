import { FileSearch, LoaderCircle, Play, RotateCw } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'

import { useMe } from '@/features/auth'
import { EvidenceTab, TimelineTab } from '@/features/evidence'
import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { MonoText } from '@/shared/ui/mono-text'
import { PageHeader } from '@/shared/ui/page-header'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Skeleton } from '@/shared/ui/skeleton'

import { useCase, useCaseReport, useCaseRuns, useStartInvestigation } from '../api'
import { useInvestigationEvents } from '../hooks/use-investigation-events'
import { formatDate, toSeverity } from '../lib/display'
import type { CaseReport, InvestigationRun } from '../types'
import { ClaimsTab } from './claims-tab'
import { InvestigationTimeline } from './investigation-timeline'
import { LifecycleTrack } from './lifecycle-track'
import { Card, Identifiers, PredictedNext, TopClaims } from './overview-cards'
import { ReportView } from './report-view'

const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'evidence', label: 'Evidence' },
  { id: 'claims', label: 'Claims' },
  { id: 'timeline', label: 'Timeline' },
  { id: 'report', label: 'Report' },
] as const
type TabId = (typeof TABS)[number]['id']

/** Case workspace (Stitch `case_workspace`): header, tabs, Overview and Report. */
export function CaseWorkspace({ caseId }: { caseId: string }) {
  const [params] = useSearchParams()
  const tab: TabId = TABS.find((t) => t.id === params.get('tab'))?.id ?? 'overview'
  const caseQuery = useCase(caseId)
  const runs = useCaseRuns(caseId)
  const latest = runs.data?.[0]
  const hasReport = runs.data?.some((run) => run.status === 'succeeded') ?? false
  const report = useCaseReport(caseId, hasReport)
  const reportData = hasReport ? (report.data ?? null) : null
  const { events } = useInvestigationEvents(caseId, latest?.id)
  const start = useStartInvestigation(caseId)
  const { data: account } = useMe()
  const canRun = account?.role !== 'viewer'
  const active = latest?.status === 'queued' || latest?.status === 'running'

  if (caseQuery.isPending) return <WorkspaceSkeleton />
  if (caseQuery.isError) {
    return (
      <EmptyState
        icon={FileSearch}
        title="Case not found"
        description="It does not exist or belongs to another workspace."
        actions={
          <Button asChild variant="outline">
            <Link to="/cases">Back to cases</Link>
          </Button>
        }
      />
    )
  }
  const item = caseQuery.data
  const runButton = canRun ? (
    <Button
      disabled={active || start.isPending}
      onClick={() => {
        start.mutate(undefined, {
          onError: (error) => {
            showErrorToast('Could not start the investigation', error)
          },
        })
      }}
    >
      {active ? <LoaderCircle className="animate-spin" aria-hidden /> : <Play aria-hidden />}
      {active ? 'Investigating…' : 'Run investigation'}
    </Button>
  ) : undefined

  return (
    <div className="space-y-5">
      <PageHeader
        divider={false}
        title={
          <span className="flex flex-wrap items-center gap-3">
            {item.title}
            {item.risk_level && <SeverityDot severity={toSeverity(item.risk_level)} />}
          </span>
        }
        meta={
          <span className="flex flex-wrap gap-x-2 text-[13px] text-muted-foreground">
            <MonoText>{item.reference}</MonoText>
            <span>· Created {formatDate(item.created_at)}</span>
            <span>· {item.evidence_count} evidence item(s)</span>
          </span>
        }
        actions={runButton}
      />
      <nav aria-label="Case sections" className="flex gap-5 border-b text-sm">
        {TABS.map(({ id, label }) => (
          <Link
            key={id}
            to={`?tab=${id}`}
            aria-current={tab === id ? 'page' : undefined}
            className={cn(
              '-mb-px border-b-2 pb-2.5',
              tab === id
                ? 'border-primary font-medium text-foreground'
                : 'border-transparent text-muted-foreground hover:text-foreground',
            )}
          >
            {label}
            {id === 'evidence' && (
              <span className="ml-1.5 font-mono text-xs text-muted-foreground">
                {item.evidence_count}
              </span>
            )}
            {id === 'claims' && reportData && (
              <span className="ml-1.5 font-mono text-xs text-muted-foreground">
                {reportData.claims.length}
              </span>
            )}
          </Link>
        ))}
      </nav>
      {tab === 'evidence' ? (
        <EvidenceTab caseId={caseId} canEdit={canRun} />
      ) : tab === 'timeline' ? (
        <TimelineTab caseId={caseId} />
      ) : runs.isError || report.isError ? (
        <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
          <p className="font-medium">The investigation data could not be loaded.</p>
          <Button
            className="mt-3"
            variant="outline"
            onClick={() => void runs.refetch().then(() => report.refetch())}
          >
            <RotateCw aria-hidden />
            Retry
          </Button>
        </div>
      ) : runs.isPending || (hasReport && report.isPending) ? (
        <WorkspaceSkeleton compact />
      ) : !latest ? (
        <EmptyState
          icon={FileSearch}
          title="No investigation yet"
          description="Run an investigation to extract identifiers, corroborate claims and place the case on the fraud lifecycle."
          actions={runButton}
        />
      ) : tab === 'claims' ? (
        <ClaimsTab caseId={caseId} canGiveFeedback={canRun} />
      ) : tab === 'report' ? (
        reportData ? (
          <ReportView report={reportData} />
        ) : (
          <p className="text-sm text-muted-foreground">
            The report appears when the investigation finishes.
          </p>
        )
      ) : (
        <Overview run={latest} report={reportData} events={events} />
      )}
    </div>
  )
}

function Overview({
  run,
  report,
  events,
}: {
  run: InvestigationRun
  report: CaseReport | null
  events: Parameters<typeof InvestigationTimeline>[0]['events']
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card title="Fraud lifecycle" className="lg:col-span-3">
        {report ? (
          <>
            <LifecycleTrack
              current={report.current_stage?.id}
              reached={report.reached_stages ?? []}
              stages={report.stages ?? []}
            />
            <p className="mt-4 border-t pt-3 text-[13px] text-muted-foreground">
              {report.current_stage ? (
                <>
                  Current stage:{' '}
                  <span className="text-foreground">{report.current_stage.name}</span> · confidence{' '}
                  <span className="font-mono text-foreground">
                    {report.current_stage.confidence.toFixed(2)}
                  </span>
                </>
              ) : (
                'No fraud stage reached.'
              )}
            </p>
          </>
        ) : (
          <Skeleton className="h-16 w-full" />
        )}
      </Card>
      <Card
        title="Top claims"
        className="lg:col-span-2"
        aside={
          report && (
            <Link to="?tab=claims" className="text-xs text-primary hover:underline">
              All {report.claims.length} claims
            </Link>
          )
        }
      >
        {report ? <TopClaims claims={report.claims} /> : <Skeleton className="h-32 w-full" />}
      </Card>
      <Card title="Predicted next stage">
        {report ? (
          <PredictedNext predictions={report.predicted_next} />
        ) : (
          <Skeleton className="h-32 w-full" />
        )}
      </Card>
      <Card title="Investigation run" className="lg:col-span-2">
        <InvestigationTimeline run={run} events={events} />
      </Card>
      <Card title="Identifiers found">
        {report ? (
          <Identifiers identifiers={report.identifiers} />
        ) : (
          <Skeleton className="h-20 w-full" />
        )}
      </Card>
    </div>
  )
}

function WorkspaceSkeleton({ compact = false }: { compact?: boolean }) {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading case">
      {!compact && <Skeleton className="h-8 w-80" />}
      <Skeleton className="h-28 w-full" />
      <div className="grid gap-4 lg:grid-cols-3">
        <Skeleton className="h-48 lg:col-span-2" />
        <Skeleton className="h-48" />
      </div>
    </div>
  )
}
