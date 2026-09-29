import { cn } from '@/shared/lib/utils'

/** Watchlist status as a tinted chip with a dot and text (colour is never the only signal). */
export function WatchlistStatusChip({ status, className }: { status: string; className?: string }) {
  const malicious = status === 'malicious'
  return (
    <span
      data-status={status}
      className={cn(
        'inline-flex h-[22px] items-center gap-1.5 rounded-md px-2 text-xs font-medium',
        malicious
          ? 'bg-severity-critical/10 text-severity-critical'
          : 'bg-severity-medium/10 text-severity-medium',
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          'size-1.5 rounded-full',
          malicious ? 'bg-severity-critical' : 'bg-severity-medium',
        )}
      />
      {malicious ? 'Malicious' : 'Suspicious'}
    </span>
  )
}
