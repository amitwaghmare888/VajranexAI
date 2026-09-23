import { LayoutDashboard, Plus, ScanSearch } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function DashboardPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Case activity, risk and stage distribution, and identifiers reused across cases."
      />
      <EmptyState
        icon={LayoutDashboard}
        title="No activity yet"
        description="Metrics appear here once cases have been investigated. Start with a case, or run a quick check on a single message."
        actions={
          <>
            <Button asChild>
              <Link to="/cases">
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
