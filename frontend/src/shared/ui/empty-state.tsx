import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'

interface EmptyStateProps {
  icon: LucideIcon
  title: string
  description: string
  /** Primary (and optional secondary) action. Every empty state offers a next step. */
  actions?: ReactNode
  className?: string
}

/**
 * Empty state (DESIGN.md): small icon in a bordered square, one-line title, one-sentence
 * explanation and one primary action, on a solid card.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  actions,
  className,
}: EmptyStateProps) {
  return (
    <section
      aria-label={title}
      className={cn(
        'flex flex-col items-center justify-center rounded-xl border bg-card px-6 py-16 text-center',
        className,
      )}
    >
      <div className="mb-4 flex size-10 items-center justify-center rounded-lg border bg-surface-2 text-muted-foreground">
        <Icon className="size-5" aria-hidden />
      </div>
      <h2 className="text-base font-semibold">{title}</h2>
      <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{description}</p>
      {actions ? <div className="mt-6 flex flex-wrap justify-center gap-2">{actions}</div> : null}
    </section>
  )
}
