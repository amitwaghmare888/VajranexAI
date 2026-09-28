import { Bell, Moon, PanelLeft, Search, Sun } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useMatches, useParams } from 'react-router'

import { useCase } from '@/features/cases'
import { useCommandPalette } from '@/features/command-palette'
import { useTheme } from '@/shared/lib/theme'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/shared/ui/breadcrumb'
import { Button } from '@/shared/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'
import { Kbd, KbdGroup } from '@/shared/ui/kbd'
import { Separator } from '@/shared/ui/separator'
import { useSidebar } from '@/shared/ui/sidebar'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { isRouteHandle, type RouteHandle } from '../route-handle'

function useCurrentHandle(): RouteHandle | undefined {
  const matches = useMatches()
  const handle = [...matches].reverse().find((match) => isRouteHandle(match.handle))?.handle
  return isRouteHandle(handle) ? handle : undefined
}

/** A case page is titled by its reference (VX-2026-0001) once the case has loaded. */
function PageTitle({ fallback }: { fallback: string }) {
  const { caseId } = useParams()
  const { data } = useCase(caseId && caseId !== 'new' ? caseId : '')
  return <>{caseId && data ? data.reference : fallback}</>
}

/** Icon button with the tooltip DESIGN.md requires on every icon-only control. */
function IconAction({
  label,
  hint,
  children,
}: {
  label: string
  hint?: ReactNode
  children: ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent>
        {label}
        {hint}
      </TooltipContent>
    </Tooltip>
  )
}

/** 48px translucent top bar: sidebar toggle, breadcrumb, search, notifications, theme. */
export function TopBar() {
  const handle = useCurrentHandle()
  const { setOpen } = useCommandPalette()
  const { toggleSidebar } = useSidebar()
  const { theme, toggleTheme } = useTheme()
  const nextTheme = theme === 'dark' ? 'light' : 'dark'
  const openPalette = () => {
    setOpen(true)
  }

  return (
    <header className="sticky top-0 z-20 flex h-12 shrink-0 items-center gap-2 border-b material-bar px-3">
      <IconAction
        label="Toggle sidebar"
        hint={
          <KbdGroup>
            <Kbd>Ctrl</Kbd>
            <Kbd>B</Kbd>
          </KbdGroup>
        }
      >
        <Button variant="ghost" size="icon-sm" onClick={toggleSidebar} aria-label="Toggle sidebar">
          <PanelLeft aria-hidden />
        </Button>
      </IconAction>
      <Separator orientation="vertical" className="mx-1 data-[orientation=vertical]:h-4" />
      <Breadcrumb>
        <BreadcrumbList>
          <BreadcrumbItem className="hidden sm:block">Workspace</BreadcrumbItem>
          {handle?.parent ? (
            <>
              <BreadcrumbSeparator className="hidden sm:block" />
              <BreadcrumbItem>
                <BreadcrumbLink asChild>
                  <Link to={handle.parent.to}>{handle.parent.title}</Link>
                </BreadcrumbLink>
              </BreadcrumbItem>
            </>
          ) : null}
          {handle ? (
            <>
              <BreadcrumbSeparator className="hidden sm:block" />
              <BreadcrumbItem>
                <BreadcrumbPage className="font-medium">
                  <PageTitle fallback={handle.title} />
                </BreadcrumbPage>
              </BreadcrumbItem>
            </>
          ) : null}
        </BreadcrumbList>
      </Breadcrumb>

      <div className="ml-auto flex items-center gap-1.5">
        <button
          type="button"
          onClick={openPalette}
          aria-label="Search cases, phones and URLs (Ctrl K)"
          className="hidden h-8 w-80 items-center gap-2 rounded-lg border bg-surface-3 px-2.5 text-sm text-tertiary transition-colors duration-150 hover:border-border-strong focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background focus-visible:outline-none md:flex"
        >
          <Search className="size-4 shrink-0" aria-hidden />
          <span className="flex-1 truncate text-left">Search cases, phones, URLs</span>
          <KbdGroup>
            <Kbd>Ctrl</Kbd>
            <Kbd>K</Kbd>
          </KbdGroup>
        </button>
        <IconAction label="Search">
          <Button
            variant="ghost"
            size="icon-sm"
            className="md:hidden"
            onClick={openPalette}
            aria-label="Search"
          >
            <Search aria-hidden />
          </Button>
        </IconAction>

        <Separator orientation="vertical" className="mx-1 data-[orientation=vertical]:h-4" />

        <DropdownMenu>
          <IconAction label="Notifications">
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-sm" aria-label="Notifications">
                <Bell aria-hidden />
              </Button>
            </DropdownMenuTrigger>
          </IconAction>
          <DropdownMenuContent align="end" sideOffset={8} className="w-80">
            <DropdownMenuLabel className="text-sm font-semibold text-foreground">
              Notifications
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <div className="px-2 py-6 text-center">
              <p className="text-sm font-medium">No notifications yet</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Watchlist matches and finished investigations will appear here.
              </p>
            </div>
          </DropdownMenuContent>
        </DropdownMenu>

        <IconAction label={`Switch to ${nextTheme} theme`}>
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={toggleTheme}
            aria-label={`Switch to ${nextTheme} theme`}
          >
            {theme === 'dark' ? <Sun aria-hidden /> : <Moon aria-hidden />}
          </Button>
        </IconAction>
      </div>
    </header>
  )
}
