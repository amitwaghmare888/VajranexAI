import { Outlet } from 'react-router'

import { CommandPaletteProvider } from '@/features/command-palette'
import { isBoolean, useLocalStorageState } from '@/shared/lib/use-local-storage-state'
import { SidebarInset, SidebarProvider } from '@/shared/ui/sidebar'

import { AppSidebar } from './app-sidebar'
import { TopBar } from './top-bar'

const SIDEBAR_STATE_KEY = 'vajranex-sidebar-open'

/**
 * Authenticated app layout: sidebar (240px, or a 56px icon rail; Ctrl+B toggles and the choice
 * is remembered per browser), translucent top bar and the routed page.
 */
export function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useLocalStorageState(SIDEBAR_STATE_KEY, true, isBoolean)

  return (
    <SidebarProvider open={sidebarOpen} onOpenChange={setSidebarOpen}>
      <CommandPaletteProvider>
        <AppSidebar />
        {/* min-w-0: a wide table scrolls inside its card instead of widening the page. */}
        <SidebarInset className="min-w-0">
          <TopBar />
          <main id="main" className="mx-auto w-full max-w-300 flex-1 px-6 py-6">
            <Outlet />
          </main>
        </SidebarInset>
      </CommandPaletteProvider>
    </SidebarProvider>
  )
}
