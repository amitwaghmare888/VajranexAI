import { KeyRound, Settings } from 'lucide-react'

import { SystemHealthPanel } from '@/features/system-status'
import { ComingSoonButton } from '@/shared/ui/coming-soon-button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function SettingsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Profile, workspace, integrations, offline mode, usage and system health."
      />
      <SystemHealthPanel />
      <EmptyState
        icon={Settings}
        title="No configurable settings yet"
        description="Profile, workspace and integration settings arrive with sign-in. API keys are only ever set on the server and shown masked here."
        actions={
          <ComingSoonButton label="Configure integrations" icon={KeyRound} availableIn="Sprint 2" />
        }
      />
    </div>
  )
}
