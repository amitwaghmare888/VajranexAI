import { FolderOpen, Plus } from 'lucide-react'

import { ComingSoonButton } from '@/shared/ui/coming-soon-button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function CasesPage() {
  return (
    <div className="space-y-6">
      <PageHeader title="Cases" description="All investigations in this workspace." />
      <EmptyState
        icon={FolderOpen}
        title="No cases yet"
        description="Create your first case to upload evidence and run a multi-agent investigation."
        actions={<ComingSoonButton label="New case" icon={Plus} availableIn="Sprint 1" />}
      />
    </div>
  )
}
