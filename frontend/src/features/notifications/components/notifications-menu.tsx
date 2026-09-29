import { Bell } from 'lucide-react'
import { useNavigate } from 'react-router'

import { formatRelative } from '@/shared/lib/format-relative'
import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { useMarkAllNotificationsRead, useMarkNotificationRead, useNotifications } from '../api'

const MAX_BADGE = 9

/** Top-bar bell: the unread count as a badge and the newest notifications with read state.
 * Opening one marks it read and goes to its case. */
export function NotificationsMenu() {
  const notifications = useNotifications()
  const markRead = useMarkNotificationRead()
  const markAll = useMarkAllNotificationsRead()
  const navigate = useNavigate()
  const unread = notifications.data?.unread ?? 0
  const items = notifications.data?.items ?? []
  const label = unread > 0 ? `Notifications, ${String(unread)} unread` : 'Notifications'
  return (
    <DropdownMenu>
      <Tooltip>
        <TooltipTrigger asChild>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label={label} className="relative">
              <Bell aria-hidden />
              {unread > 0 && (
                <span
                  aria-hidden
                  className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-severity-critical px-1 font-mono text-[10px] leading-none text-white"
                >
                  {unread > MAX_BADGE ? `${String(MAX_BADGE)}+` : unread}
                </span>
              )}
            </Button>
          </DropdownMenuTrigger>
        </TooltipTrigger>
        <TooltipContent>{label}</TooltipContent>
      </Tooltip>
      <DropdownMenuContent align="end" sideOffset={8} className="w-96">
        <div className="flex items-center justify-between">
          <DropdownMenuLabel className="text-sm font-semibold text-foreground">
            Notifications
          </DropdownMenuLabel>
          {unread > 0 && (
            <button
              type="button"
              className="px-2 text-xs text-primary hover:underline"
              onClick={() => {
                markAll.mutate()
              }}
            >
              Mark all read
            </button>
          )}
        </div>
        <DropdownMenuSeparator />
        {notifications.isError ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">
            Notifications could not be loaded.
          </p>
        ) : items.length === 0 ? (
          <div className="px-2 py-6 text-center">
            <p className="text-sm font-medium">No notifications yet</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Watchlist matches in new investigations appear here.
            </p>
          </div>
        ) : (
          items.map((item) => (
            <DropdownMenuItem
              key={item.id}
              data-read={item.read}
              onSelect={() => {
                if (!item.read) markRead.mutate(item.id)
                if (item.link) void navigate(item.link)
              }}
              className="flex items-start gap-2 py-2"
            >
              <span
                aria-hidden
                className={cn(
                  'mt-1.5 size-1.5 shrink-0 rounded-full',
                  item.read ? 'bg-transparent' : 'bg-primary',
                )}
              />
              <span className="min-w-0 flex-1">
                <span className={cn('block text-sm', !item.read && 'font-medium')}>
                  {item.title}
                </span>
                <span className="block truncate text-xs text-muted-foreground">{item.body}</span>
                <span className="block font-mono text-[11px] text-muted-foreground">
                  {formatRelative(item.created_at)}
                  <span className="sr-only">{item.read ? ', read' : ', unread'}</span>
                </span>
              </span>
            </DropdownMenuItem>
          ))
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
