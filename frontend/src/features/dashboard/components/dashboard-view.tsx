import { FolderOpen, Plus, RotateCw } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { Skeleton } from '@/shared/ui/skeleton'

import { useDashboardSummary } from '../api'
import { useDashboardRange } from '../lib/range'
import { KpiRow } from './kpi-row'
import { LiveInvestigations } from './live-investigations'
import { RecentCases } from './recent-cases'
import { ReusedIdentifiers } from './reused-identifiers'
import { StageChart } from './stage-chart'

/** Dashboard body (Stitch `investigator_dashboard`): KPIs, stage chart, reused identifiers,
 * recent cases and live investigations, with loading, empty and error states. */
export function DashboardView() {
  const [range] = useDashboardRange()
  const { data, isPending, isError, error, refetch, isFetching } = useDashboardSummary(range)

  if (isError) {
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The dashboard could not be loaded.</p>
        <details className="mt-1 text-xs text-muted-foreground">
          <summary className="cursor-pointer">Details</summary>
          <p className="mt-1 font-mono">{error.message}</p>
        </details>
        <Button className="mt-3" variant="outline" onClick={() => void refetch()}>
          <RotateCw className={isFetching ? 'animate-spin' : undefined} aria-hidden />
          Retry
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <KpiRow summary={data} />
      {isPending ? (
        <div className="space-y-4" aria-busy="true" aria-label="Loading dashboard">
          <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </div>
          <Skeleton className="h-56 w-full" />
        </div>
      ) : data.total_cases === 0 ? (
        <EmptyState
          icon={FolderOpen}
          title="No cases yet"
          description="Create a case and run an investigation; stages, reused identifiers and activity appear here."
          actions={
            <Button asChild>
              <Link to="/cases/new">
                <Plus aria-hidden />
                Create a case
              </Link>
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <StageChart counts={data.cases_per_stage} />
            <ReusedIdentifiers items={data.reused_identifiers} />
          </div>
          <RecentCases cases={data.recent_cases} total={data.total_cases} />
          <LiveInvestigations runs={data.running} />
        </>
      )}
    </div>
  )
}
