import { Skeleton } from '@/shared/ui/skeleton'

/** Fallback while a page chunk loads: the shape of a page header and a content card. */
export function PageSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading page">
      <div className="space-y-2 border-b pb-5">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="h-4 w-80 max-w-full" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-[124px] rounded-xl" />
        ))}
      </div>
      <Skeleton className="h-64 rounded-xl" />
    </div>
  )
}

/** Fallback while the public landing page chunk loads. */
export function LandingSkeleton() {
  return (
    <div
      className="flex min-h-svh flex-col justify-between bg-[#020403] p-8 sm:p-14"
      aria-busy="true"
      aria-label="Loading"
    >
      <div className="flex items-center justify-between">
        <Skeleton className="h-5 w-28 bg-emerald-950/40" />
        <Skeleton className="h-9 w-28 rounded-full bg-emerald-950/40" />
      </div>
      <div className="max-w-xl space-y-4">
        <Skeleton className="h-4 w-24 bg-emerald-950/40" />
        <Skeleton className="h-16 w-72 bg-emerald-950/40" />
        <Skeleton className="h-16 w-80 bg-emerald-950/40" />
        <Skeleton className="h-5 w-96 max-w-full bg-emerald-950/40" />
      </div>
      <div />
    </div>
  )
}

/** Fallback while the sign-in or sign-up chunk loads: centered obsidian emerald glass skeleton. */
export function AuthSkeleton() {
  return (
    <div
      className="flex min-h-svh items-center justify-center bg-[#020503] px-5"
      aria-busy="true"
      aria-label="Loading"
    >
      <div className="w-full max-w-[420px] space-y-4 rounded-[24px] border border-emerald-400/20 bg-[#070b08]/80 px-8 py-11">
        <Skeleton className="h-10 w-28" />
        <Skeleton className="h-4 w-48" />
        <Skeleton className="mt-6 h-[52px] w-full rounded-xl" />
        <Skeleton className="h-[52px] w-full rounded-xl" />
        <Skeleton className="mt-2 h-[50px] w-full rounded-xl" />
      </div>
    </div>
  )
}
