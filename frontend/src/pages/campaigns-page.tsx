import { FolderOpen, Network } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function CampaignsPage() {
  return (
    <div className="space-y-6">
      <PageHeader title="Campaigns" description="Groups of cases linked by shared identifiers." />
      <EmptyState
        icon={Network}
        title="No campaigns detected yet"
        description="Campaigns appear when two or more cases share a phone number, UPI ID, domain or account."
        actions={
          <Button asChild variant="outline">
            <Link to="/cases">
              <FolderOpen aria-hidden />
              Go to cases
            </Link>
          </Button>
        }
      />
    </div>
  )
}
