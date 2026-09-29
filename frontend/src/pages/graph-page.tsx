import { WorkspaceGraph } from '@/features/graph'
import { PageHeader } from '@/shared/ui/page-header'

export function GraphPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Graph"
        description="Every case, identifier and link in the workspace."
        divider={false}
      />
      <WorkspaceGraph />
    </div>
  )
}
