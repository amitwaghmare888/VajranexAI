import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

interface EmptyStateProps {
  icon: LucideIcon
  title: string
  description: string
  /** Primary (and optional secondary) action. Every empty state offers a next step. */
  actions?: ReactNode
}

/** Calm, illustration-free empty state: icon, message and a primary action. */
export function EmptyState({ icon: Icon, title, description, actions }: EmptyStateProps) {
  return (
    <section
      aria-label={title}
      className="flex flex-col items-center justify-center rounded-lg border border-dashed bg-card/40 px-6 py-16 text-center"
    >
      <div className="mb-4 flex size-10 items-center justify-center rounded-lg border bg-muted text-muted-foreground">
        <Icon className="size-5" aria-hidden />
      </div>
      <h2 className="text-base font-medium">{title}</h2>
      <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{description}</p>
      {actions ? <div className="mt-6 flex flex-wrap justify-center gap-2">{actions}</div> : null}
    </section>
  )
}
