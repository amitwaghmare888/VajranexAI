import { Moon, Search, Sun } from 'lucide-react'
import { useMatches } from 'react-router'

import { useCommandPalette } from '@/features/command-palette'
import { useTheme } from '@/shared/lib/theme'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/shared/ui/breadcrumb'
import { Button } from '@/shared/ui/button'
import { Kbd, KbdGroup } from '@/shared/ui/kbd'
import { Separator } from '@/shared/ui/separator'
import { SidebarTrigger } from '@/shared/ui/sidebar'

import { isRouteHandle } from '../route-handle'

function useCurrentTitle(): string | undefined {
  const matches = useMatches()
  const handle = [...matches].reverse().find((match) => isRouteHandle(match.handle))?.handle
  return isRouteHandle(handle) ? handle.title : undefined
}

/** Sticky header: sidebar toggle, breadcrumb, global search (opens palette), theme toggle. */
export function TopBar() {
  const title = useCurrentTitle()
  const { setOpen } = useCommandPalette()
  const { theme, toggleTheme } = useTheme()
  const nextTheme = theme === 'dark' ? 'light' : 'dark'

  return (
    <header className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 border-b bg-background/80 px-3 backdrop-blur">
      <SidebarTrigger aria-label="Toggle sidebar" />
      <Separator orientation="vertical" className="mx-1 data-[orientation=vertical]:h-4" />
      <Breadcrumb>
        <BreadcrumbList>
          <BreadcrumbItem className="hidden sm:block">Workspace</BreadcrumbItem>
          {title ? (
            <>
              <BreadcrumbSeparator className="hidden sm:block" />
              <BreadcrumbItem>
                <BreadcrumbPage>{title}</BreadcrumbPage>
              </BreadcrumbItem>
            </>
          ) : null}
        </BreadcrumbList>
      </Breadcrumb>

      <div className="ml-auto flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          className="w-56 justify-start gap-2 font-normal text-muted-foreground"
          onClick={() => {
            setOpen(true)
          }}
        >
          <Search aria-hidden />
          <span className="flex-1 text-left">Search or jump to…</span>
          <KbdGroup>
            <Kbd>Ctrl</Kbd>
            <Kbd>K</Kbd>
          </KbdGroup>
        </Button>
        <Button
          variant="ghost"
          size="icon-sm"
          onClick={toggleTheme}
          aria-label={`Switch to ${nextTheme} theme`}
        >
          {theme === 'dark' ? <Sun aria-hidden /> : <Moon aria-hidden />}
        </Button>
      </div>
    </header>
  )
}
