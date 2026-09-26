import { RefreshCw, ServerCrash } from 'lucide-react'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { Skeleton } from '@/shared/ui/skeleton'

import { useReadiness } from '../api'

const CHECK_LABEL: Record<string, string> = { database: 'Provenance database' }

/** Per-dependency readiness list with loading, error and success states. */
export function SystemHealthPanel() {
  const { data, isPending, isError, error, refetch, isFetching } = useReadiness()

  return (
    <section aria-labelledby="system-health-title" className="rounded-xl border bg-card">
      <div className="flex items-center justify-between border-b px-5 py-4">
        <div>
          <h2 id="system-health-title" className="text-base font-semibold">
            System health
          </h2>
          <p className="text-[13px] text-muted-foreground">
            Live readiness of backend dependencies.
          </p>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => void refetch()}
          disabled={isFetching}
          aria-label="Re-check system health"
        >
          <RefreshCw className={cn(isFetching && 'animate-spin')} aria-hidden />
          Re-check
        </Button>
      </div>

      {isPending ? (
        <div className="space-y-2 px-5 py-4" aria-label="Loading system health">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-5 w-1/2" />
        </div>
      ) : isError ? (
        <div role="alert" className="flex items-start gap-3 px-5 py-4 text-sm">
          <ServerCrash className="mt-0.5 size-4 shrink-0 text-status-offline" aria-hidden />
          <div>
            <p className="font-medium">The API is not reachable.</p>
            <p className="text-muted-foreground">
              Start the backend with <code className="font-mono text-xs">just backend</code> and
              re-check.
            </p>
            <details className="mt-2 text-xs text-muted-foreground">
              <summary className="cursor-pointer">Details</summary>
              <p className="mt-1 font-mono">{error.message}</p>
            </details>
          </div>
        </div>
      ) : (
        <ul className="divide-y">
          {Object.entries(data.checks).map(([name, check]) => (
            <li key={name} className="flex items-center justify-between px-5 py-3 text-sm">
              <span>{CHECK_LABEL[name] ?? name}</span>
              <span className="flex items-center gap-2">
                <span
                  aria-hidden
                  className={cn(
                    'size-2 rounded-full',
                    check.status === 'ok' ? 'bg-status-online' : 'bg-status-offline',
                  )}
                />
                <span className="text-xs text-muted-foreground">
                  {check.status === 'ok'
                    ? 'Operational'
                    : `Failing${check.detail ? `: ${check.detail}` : ''}`}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
