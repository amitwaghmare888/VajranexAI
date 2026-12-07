import { RotateCw, ServerCrash } from 'lucide-react'

import { Button } from '@/shared/ui/button'
import { LogoMark } from '@/shared/ui/logo-mark'
import { Skeleton } from '@/shared/ui/skeleton'

/** Shown while `/auth/me` resolves: the shape of the app shell, no blank screen. */
export function SessionSkeleton() {
  return (
    <div
      className="flex min-h-svh bg-background"
      aria-busy="true"
      aria-label="Loading your session"
    >
      <div className="hidden w-60 shrink-0 flex-col gap-3 border-r bg-sidebar p-2 md:flex">
        <div className="flex h-8 items-center gap-2.5 px-2">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-emerald-400/25 bg-emerald-500/12">
            <LogoMark size={16} decorative />
          </div>
          <Skeleton className="h-4 flex-1" />
        </div>
        <div className="mt-4 space-y-1.5">
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-8 w-full" />
          ))}
        </div>
        <Skeleton className="mt-auto h-10 w-full" />
      </div>
      <div className="flex-1">
        <div className="flex h-12 items-center border-b px-4">
          <Skeleton className="h-4 w-40" />
        </div>
        <div className="mx-auto max-w-300 space-y-4 px-6 py-6">
          <Skeleton className="h-7 w-48" />
          <Skeleton className="h-4 w-96 max-w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    </div>
  )
}

/** Shown when the session cannot be checked at all (API unreachable or failing). */
export function SessionError({ onRetry, retrying }: { onRetry: () => void; retrying: boolean }) {
  return (
    <div className="flex min-h-svh items-center justify-center bg-background px-6">
      <section className="max-w-sm text-center" aria-labelledby="session-error-title">
        <div className="mx-auto mb-4 flex size-10 items-center justify-center rounded-lg border bg-surface-2 text-muted-foreground">
          <ServerCrash className="size-5" aria-hidden />
        </div>
        <h1 id="session-error-title" className="text-base font-medium">
          Cannot reach the VAJRANEX API
        </h1>
        <p className="mt-1.5 text-sm text-muted-foreground">
          Your session could not be checked. Make sure the backend is running, then try again.
        </p>
        <Button className="mt-6" variant="outline" onClick={onRetry} disabled={retrying}>
          <RotateCw className={retrying ? 'animate-spin' : undefined} aria-hidden />
          Retry
        </Button>
      </section>
    </div>
  )
}
