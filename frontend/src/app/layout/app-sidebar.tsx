import { Link, useLocation } from 'react-router'

import { UserMenu } from '@/features/auth'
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

/** Collapsible (icon rail) primary navigation. Ctrl+B toggles it. */
export function AppSidebar() {
  const { pathname } = useLocation()

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild tooltip="VAJRANEX AI">
              <Link to="/dashboard">
                <span className="flex aspect-square size-8 items-center justify-center rounded-md bg-primary text-sm font-semibold text-primary-foreground">
                  V
                </span>
                <span className="grid flex-1 text-left leading-tight">
                  <span className="truncate text-sm font-semibold tracking-tight">VAJRANEX AI</span>
                  <span className="truncate text-xs text-muted-foreground">
                    Investigation workspace
                  </span>
                </span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Workspace</SidebarGroupLabel>
          <SidebarGroupContent>
            <nav aria-label="Primary">
              <SidebarMenu>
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

      <SidebarFooter>
        <ApiStatusIndicator />
        <UserMenu />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
