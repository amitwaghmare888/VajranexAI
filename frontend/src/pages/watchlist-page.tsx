import { Eye, FolderOpen } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'

export function WatchlistPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Watchlist"
        description="Identifiers marked malicious. New cases that contain them are flagged automatically."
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
