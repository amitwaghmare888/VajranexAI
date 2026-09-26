import { Link } from 'react-router'

import { cn } from '@/shared/lib/utils'
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
} from '@/shared/ui/sidebar'

import { useReadiness } from '../api'

type ApiState = 'online' | 'degraded' | 'offline'

const STATE_LABEL: Record<ApiState, string> = {
  online: 'API online',
  degraded: 'API degraded',
  offline: 'API offline',
}

const STATE_DOT: Record<ApiState, string> = {
  online: 'bg-status-online',
  degraded: 'bg-status-degraded',
  offline: 'bg-status-offline',
}

/** Sidebar footer item showing backend reachability; the label is always text, not color only. */
export function ApiStatusIndicator() {
  const { data, isPending, isError } = useReadiness()

  if (isPending) {
    return <SidebarMenuSkeleton showIcon aria-label="Checking API status" />
  }

  const state: ApiState = isError ? 'offline' : data.status === 'ready' ? 'online' : 'degraded'
  const label = STATE_LABEL[state]

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <SidebarMenuButton asChild size="sm" tooltip={label}>
          <Link to="/settings" aria-label={`${label}. Open system health`}>
            <span className="flex size-4 items-center justify-center" aria-hidden>
              <span className={cn('size-2 rounded-full', STATE_DOT[state])} />
            </span>
            <span className="text-xs text-muted-foreground">{label}</span>
          </Link>
        </SidebarMenuButton>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
