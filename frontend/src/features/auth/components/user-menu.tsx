import { ChevronsUpDown, LogOut, Settings } from 'lucide-react'
import { Link, useNavigate } from 'react-router'

import { showErrorToast } from '@/shared/ui/error-toast'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
  useSidebar,
} from '@/shared/ui/sidebar'

import { useMe, useSignOut } from '../api'
import type { Role } from '../types'

const ROLE_LABEL: Record<Role, string> = {
  admin: 'Admin',
  investigator: 'Investigator',
  viewer: 'Viewer',
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  const letters = parts.length > 1 ? [parts[0], parts.at(-1)] : [parts[0]]
  return (
    letters
      .map((part) => part?.[0] ?? '')
      .join('')
      .toUpperCase() || '?'
  )
}

/** Sidebar footer account menu: name, workspace, role and sign out. */
export function UserMenu() {
  const { data: account } = useMe()
  const signOut = useSignOut()
  const navigate = useNavigate()
  const { isMobile } = useSidebar()

  if (!account) return <SidebarMenuSkeleton showIcon aria-label="Loading account" />

  const role = ROLE_LABEL[account.role]
  const handleSignOut = () => {
    signOut.mutate(undefined, {
      onSuccess: () => void navigate('/sign-in', { replace: true }),
      onError: (error) => {
        showErrorToast('Could not sign out', error)
      },
    })
  }

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <SidebarMenuButton
              tooltip={`${account.name} · ${role}`}
              aria-label={`Account menu for ${account.name}`}
              className="h-10 data-[state=open]:bg-sidebar-accent"
            >
              <span
                aria-hidden
                className="flex size-7 shrink-0 items-center justify-center rounded-full border bg-surface-3 text-[11px] font-semibold text-foreground"
              >
                {initials(account.name)}
              </span>
              <span className="flex min-w-0 flex-1 items-center gap-2 group-data-[collapsible=icon]:hidden">
                <span className="truncate text-sm font-medium text-foreground">{account.name}</span>
                <span className="shrink-0 rounded-md border bg-surface-2 px-1.5 font-mono text-[11px] leading-4.5 text-muted-foreground">
                  {role}
                </span>
              </span>
              <ChevronsUpDown
                className="ml-auto size-4 text-muted-foreground group-data-[collapsible=icon]:hidden"
                aria-hidden
              />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            side={isMobile ? 'top' : 'right'}
            align="end"
            sideOffset={8}
            className="w-64"
          >
            <DropdownMenuLabel className="font-normal">
              <p className="truncate text-sm font-medium text-foreground">{account.name}</p>
              <p className="truncate text-xs text-muted-foreground">{account.email}</p>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuLabel className="flex items-center justify-between gap-2 font-normal">
              <span className="truncate text-xs text-muted-foreground">
                {account.workspace.name}
              </span>
              <span className="shrink-0 rounded-sm border px-1.5 py-0.5 text-[11px] font-medium">
                {role}
              </span>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuItem asChild>
                <Link to="/settings">
                  <Settings aria-hidden />
                  Settings
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={handleSignOut} disabled={signOut.isPending}>
                <LogOut aria-hidden />
                {signOut.isPending ? 'Signing out…' : 'Sign out'}
              </DropdownMenuItem>
            </DropdownMenuGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
