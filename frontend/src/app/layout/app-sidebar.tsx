import { Link, useLocation } from 'react-router'

import { useMe, UserMenu } from '@/features/auth'
import { ApiStatusIndicator } from '@/features/system-status'
import { primaryNavigation } from '@/shared/config/navigation'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from '@/shared/ui/sidebar'

function isActivePath(current: string, target: string): boolean {
  return current === target || current.startsWith(`${target}/`)
}

/** Primary navigation: 240px, or a 56px icon rail with tooltips (Ctrl+B). */
export function AppSidebar() {
  const { pathname } = useLocation()
  const { data: account } = useMe()

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="h-12 justify-center border-b px-2 py-0 group-data-[collapsible=icon]:px-2">
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              asChild
              tooltip="VAJRANEX AI"
              className="h-10 hover:bg-transparent group-data-[collapsible=icon]:hover:bg-surface-2"
            >
              <Link to="/dashboard" aria-label="VAJRANEX AI, go to dashboard">
                <span className="flex size-7 shrink-0 items-center justify-center rounded-lg bg-primary text-[13px] font-semibold text-primary-foreground shadow-[inset_0_1px_0_rgb(255_255_255/0.18)]">
                  V
                </span>
                <span className="grid min-w-0 flex-1 text-left leading-tight">
                  <span className="truncate text-sm font-semibold text-foreground">
                    VAJRANEX AI
                  </span>
                  <span className="truncate text-xs text-muted-foreground">
                    {account?.workspace.name ?? 'Investigation workspace'}
                  </span>
                </span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel className="text-[11px] font-medium tracking-[0.04em] text-muted-foreground uppercase">
            Workspace
          </SidebarGroupLabel>
          <SidebarGroupContent>
            <nav aria-label="Primary">
              <SidebarMenu className="gap-0.5">
                {primaryNavigation.map(({ title, path, icon: Icon }) => {
                  const active = isActivePath(pathname, path)
                  return (
                    <SidebarMenuItem key={path}>
                      <SidebarMenuButton asChild isActive={active} tooltip={title}>
                        <Link to={path} aria-current={active ? 'page' : undefined}>
                          <Icon aria-hidden />
                          <span>{title}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  )
                })}
              </SidebarMenu>
            </nav>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="gap-1 border-t">
        <UserMenu />
        <ApiStatusIndicator />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
