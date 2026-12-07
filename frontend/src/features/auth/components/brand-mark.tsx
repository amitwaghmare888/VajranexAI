import { cn } from '@/shared/lib/utils'
import { LogoMark } from '@/shared/ui/logo-mark'

/** Product mark and name used on auth pages (matches the sidebar header). */
export function BrandMark({ className }: { className?: string }) {
  return (
    <div className={cn('flex items-center gap-2.5', className)}>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-emerald-400/25 bg-emerald-500/12">
        <LogoMark size={16} decorative />
      </div>
      <span className="text-xs font-semibold tracking-[0.22em] text-white/95 uppercase">
        VAJRANEX.
      </span>
    </div>
  )
}
