import { Compass, LayoutDashboard } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'

export function NotFoundPage() {
  return (
    <EmptyState
      icon={Compass}
      title="Page not found"
      description="The page you asked for does not exist or has moved. Use Ctrl+K to jump anywhere."
      actions={
        <Button asChild>
          <Link to="/dashboard">
            <LayoutDashboard aria-hidden />
            Go to dashboard
          </Link>
        </Button>
      }
    />
  )
}
