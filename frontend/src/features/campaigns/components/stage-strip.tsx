import { STAGES } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

/** Compact S1 to S8 track: segments with member cases are filled, the dominant stage is
 * highlighted and named. Counts are in the tooltip and screen-reader text. */
export function StageStrip({
  distribution,
  dominant,
}: {
  distribution: Record<string, number>
  dominant: string | null
}) {
  return (
    <ol className="grid grid-cols-8 gap-1" aria-label="Current stages of the member cases">
      {STAGES.map((stage) => {
        const count = distribution[stage.id] ?? 0
        const main = stage.id === dominant
        return (
          <li key={stage.id} title={`${stage.label}: ${String(count)} case(s)`} className="min-w-0">
            <span
              className={cn(
                'block truncate font-mono text-[11px]',
                main ? 'font-medium text-primary' : 'text-muted-foreground',
              )}
            >
              S{stage.number}
              {main && ` ${stage.shortLabel}`}
            </span>
            <span
              aria-hidden
              className={cn(
                'mt-1 block h-1.5 rounded-full',
                main ? 'bg-primary' : count > 0 ? 'bg-primary/40' : 'bg-surface-3',
              )}
            />
            <span className="sr-only">
              {stage.label}: {count} case(s){main ? ', most common' : ''}
            </span>
          </li>
        )
      })}
    </ol>
  )
}
