import { cn } from '@/shared/lib/utils'

/** Product mark used on auth pages (matches the sidebar header). */
export function BrandMark({ className }: { className?: string }) {
  return (
    <div className={cn('flex items-center gap-2.5', className)}>
      <span
        aria-hidden
        className="flex size-8 items-center justify-center rounded-md bg-primary text-sm font-semibold text-primary-foreground"
      >
        V
      </span>
      <span className="text-sm font-semibold tracking-tight">VAJRANEX AI</span>
    </div>
  )
}
