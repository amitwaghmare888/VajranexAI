import { Eye, FolderOpen, Plus } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/shared/ui/button'
import { ComingSoonButton } from '@/shared/ui/coming-soon-button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function WatchlistPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Watchlist"
        description="Identifiers marked by investigators. New evidence containing them is flagged automatically."
        actions={<ComingSoonButton label="Add identifier" icon={Plus} availableIn="Sprint 3" />}
      />
      <EmptyState
        icon={Eye}
        title="Your watchlist is empty"
        description="Mark a phone number, URL, domain or account as malicious from a case to start watching for it."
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
