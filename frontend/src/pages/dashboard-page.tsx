import { Plus } from 'lucide-react'
import { Link } from 'react-router'

import { DashboardView, RangePicker, rangeDays, useDashboardRange } from '@/features/dashboard'
import { Button } from '@/shared/ui/button'
import { PageHeader } from '@/shared/ui/page-header'

export function DashboardPage() {
  const [range] = useDashboardRange()
  const description =
    range === 'all'
      ? 'Fraud activity across your workspace for all time.'
      : `Fraud activity across your workspace for the last ${String(rangeDays(range))} days.`

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description={description}
        actions={
          <>
            <RangePicker />
            <Button
              asChild
              className="h-9 rounded-lg border-0 bg-zinc-100 px-3.5 text-xs font-semibold text-zinc-950 hover:bg-white"
            >
              <Link to="/cases/new">
                <Plus aria-hidden />
                New Case
              </Link>
            </Button>
          </>
        }
      />
      <DashboardView />
    </div>
  )
}
