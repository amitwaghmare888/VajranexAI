import { MembersTable } from './members-table'
import { WorkspaceNameCard } from './workspace-name-card'

/** Settings > Workspace: the name and the members. */
export function WorkspaceSection() {
  return (
    <div className="space-y-4">
      <WorkspaceNameCard />
      <MembersTable />
    </div>
  )
}
