import { RotateCw } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from '@/shared/ui/button'
import { Skeleton } from '@/shared/ui/skeleton'

import { useIntegrations } from '../api'
import type { Integrations } from '../types'

/** Loading and error states for the sections that read the integration status. */
export function IntegrationsLoader({ children }: { children: (data: Integrations) => ReactNode }) {
  const integrations = useIntegrations()
  if (integrations.isPending) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading integrations">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    )
  }
  if (integrations.isError) {
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The integration status could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={() => void integrations.refetch()}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  return children(integrations.data)
}
