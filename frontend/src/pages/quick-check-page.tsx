import { ScanSearch } from 'lucide-react'

import { ComingSoonButton } from '@/shared/ui/coming-soon-button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function QuickCheckPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Quick Check"
        description="Early-warning mode for a single suspicious message or link."
      />
      <EmptyState
        icon={ScanSearch}
        title="Check a message or link"
        description="Paste a suspicious message or URL to get a risk rating, the likely fraud stage and plain-language advice in seconds."
        actions={
          <ComingSoonButton label="Run quick check" icon={ScanSearch} availableIn="Sprint 4" />
        }
      />
    </div>
  )
}
