import { cn } from '@/shared/lib/utils'
import { LogoMark } from '@/shared/ui/logo-mark'

/** Product mark and name used on auth pages (matches the sidebar header). */
export function BrandMark({ className }: { className?: string }) {
  return (
    <div className={cn('flex items-center gap-2.5', className)}>
      <LogoMark size={32} decorative />
      <span className="text-sm font-semibold tracking-tight">VAJRANEX AI</span>
    </div>
  )
}
