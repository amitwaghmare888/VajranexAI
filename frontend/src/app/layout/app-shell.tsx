import { Outlet } from 'react-router'

import { CommandPaletteProvider } from '@/features/command-palette'
import { SidebarInset, SidebarProvider } from '@/shared/ui/sidebar'

import { AppSidebar } from './app-sidebar'
import { TopBar } from './top-bar'

/** Authenticated app layout: sidebar, top bar and the routed page. */
export function AppShell() {
  return (
    <CommandPaletteProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset>
          <TopBar />
          <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-6 py-6">
            <Outlet />
          </main>
        </SidebarInset>
      </SidebarProvider>
    </CommandPaletteProvider>
  )
}
