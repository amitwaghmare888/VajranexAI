import { Plus } from 'lucide-react'
import { Link } from 'react-router'

import { DashboardView, RangePicker, rangeDays, useDashboardRange } from '@/features/dashboard'
import { Button } from '@/shared/ui/button'
import { PageHeader } from '@/shared/ui/page-header'

export function DashboardPage() {
  const [range] = useDashboardRange()
  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description={`Fraud activity across your workspace, last ${String(rangeDays(range))} days.`}
        actions={
          <>
            <RangePicker />
            <Button asChild>
              <Link to="/cases/new">
                <Plus aria-hidden />
                New case
              </Link>
            </Button>
          </>
        }
      />
      <DashboardView />
    </div>
  )
}
