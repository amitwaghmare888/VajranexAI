import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'

import { ThemeProvider } from '@/shared/lib/theme'
import { Toaster } from '@/shared/ui/sonner'
import { TooltipProvider } from '@/shared/ui/tooltip'

import { createQueryClient } from './query-client'

const TOOLTIP_DELAY_MS = 300

interface AppProvidersProps {
  children: ReactNode
  /** Injected in tests; a fresh client is created otherwise. */
  queryClient?: QueryClient
}

/** Global providers: server state, theme (dark default), tooltips and toasts. */
export function AppProviders({ children, queryClient }: AppProvidersProps) {
  const [client] = useState(() => queryClient ?? createQueryClient())

  return (
    <QueryClientProvider client={client}>
      <ThemeProvider defaultTheme="dark">
        <TooltipProvider delayDuration={TOOLTIP_DELAY_MS}>
          {children}
          <Toaster position="bottom-right" />
        </TooltipProvider>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
