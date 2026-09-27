import { LayoutDashboard, Link2, Plus, ScanSearch } from 'lucide-react'
import { Link } from 'react-router'

import { STAGES } from '@/shared/config/fraud'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'
import { StatCard } from '@/shared/ui/stat-card'

const KPIS = ['Open cases', 'High-risk cases', 'Confirmed claims', 'Cross-case links'] as const
const NO_DATA_HINT = 'No investigations yet'

/** Dashboard layout from the Stitch screen; every figure stays empty until cases exist. */
export function DashboardPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Fraud activity across your workspace."
        actions={
          <Button asChild>
            <Link to="/cases/new">
              <Plus aria-hidden />
              New case
            </Link>
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {KPIS.map((label) => (
          <StatCard key={label} label={label} value="—" hint={NO_DATA_HINT} />
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section aria-labelledby="stage-chart-title" className="rounded-xl border bg-card p-5">
          <div className="flex items-baseline gap-2">
            <h2 id="stage-chart-title" className="text-base font-semibold">
              Cases by fraud stage
            </h2>
            <span className="font-mono text-xs text-muted-foreground">0 cases</span>
          </div>
          <ol className="mt-6 grid grid-cols-8 gap-2" aria-label="Fraud lifecycle stages">
            {STAGES.map((stage) => (
              <li key={stage.id} className="flex min-w-0 flex-col items-center gap-2">
                <div className="flex h-24 w-full items-end">
                  <div className="h-1 w-full rounded-sm bg-surface-3" />
                </div>
                <span className="font-mono text-xs font-medium">S{stage.number}</span>
                <span className="w-full truncate text-center text-[11px] text-muted-foreground">
                  {stage.shortLabel}
                </span>
              </li>
            ))}
          </ol>
          <p className="mt-5 border-t pt-4 text-[13px] text-muted-foreground">
            Stage counts appear after the first investigation.
          </p>
        </section>

        <section
          aria-labelledby="reused-title"
          className="flex flex-col rounded-xl border bg-card p-5"
        >
          <h2 id="reused-title" className="text-base font-semibold">
            Most reused identifiers
          </h2>
          <div className="flex flex-1 flex-col items-center justify-center gap-3 py-8 text-center">
            <div className="flex size-9 items-center justify-center rounded-lg border bg-surface-2 text-muted-foreground">
              <Link2 className="size-4" aria-hidden />
            </div>
            <p className="max-w-60 text-[13px] text-muted-foreground">
              Phones, UPI IDs and domains shared by two or more cases appear here.
            </p>
          </div>
        </section>
      </div>

      <EmptyState
        icon={LayoutDashboard}
        title="No activity yet"
        description="Start with a case, or run a quick check on a single message."
        actions={
          <>
            <Button asChild>
              <Link to="/cases/new">
                <Plus aria-hidden />
                Create a case
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/quick-check">
                <ScanSearch aria-hidden />
                Quick check
              </Link>
            </Button>
          </>
        }
      />
    </div>
  )
}
