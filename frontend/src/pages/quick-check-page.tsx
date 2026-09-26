import { ScanSearch, Zap } from 'lucide-react'

import { ComingSoonButton } from '@/shared/ui/coming-soon-button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

/** Quick Check uses a narrow reading column, as in the Stitch screen. */
export function QuickCheckPage() {
  return (
    <div className="mx-auto max-w-220 space-y-6">
      <PageHeader
        title="Quick Check"
        description="Paste a suspicious message or link to get a risk rating, the likely fraud stage and what to do next."
      />
      <EmptyState
        icon={ScanSearch}
        title="Quick Check is not available yet"
        description="It will rate one message or URL in seconds, in English or Hindi, without creating a case."
        actions={<ComingSoonButton label="Check" icon={Zap} availableIn="Sprint 4" />}
      />
    </div>
  )
}
