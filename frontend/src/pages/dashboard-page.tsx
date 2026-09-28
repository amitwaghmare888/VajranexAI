import { Plus } from 'lucide-react'
import { Link } from 'react-router'

import { DashboardView } from '@/features/dashboard'
import { Button } from '@/shared/ui/button'
import { PageHeader } from '@/shared/ui/page-header'

export function DashboardPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Fraud activity across your workspace, last 30 days."
        actions={
          <Button asChild>
            <Link to="/cases/new">
              <Plus aria-hidden />
              New case
            </Link>
          </Button>
        }
      />
      <DashboardView />
    </div>
  )
}
