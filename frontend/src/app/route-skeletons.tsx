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

/** Fallback while the sign-in or sign-up chunk loads: the split layout without the globe. */
export function AuthSkeleton() {
  return (
    <div
      className="grid min-h-svh bg-background lg:grid-cols-[minmax(0,55fr)_minmax(0,45fr)]"
      aria-busy="true"
      aria-label="Loading"
    >
      <div className="dark hidden border-r bg-background lg:block" />
      <div className="flex items-center justify-center bg-card px-6">
        <div className="w-full max-w-[400px] space-y-4">
          <Skeleton className="h-7 w-28" />
          <Skeleton className="h-4 w-56" />
          <Skeleton className="mt-6 h-10 w-full" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      </div>
    </div>
  )
}
