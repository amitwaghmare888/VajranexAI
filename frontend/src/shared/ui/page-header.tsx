import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'

interface PageHeaderProps {
  title: ReactNode
  description?: ReactNode
  /** Right-aligned actions (primary action last). */
  actions?: ReactNode
  /** Line under the title for identifiers and metadata (e.g. case ID, owner, created date). */
  meta?: ReactNode
  /** Hairline divider below the header (default). Off when tabs follow directly. */
  divider?: boolean
  className?: string
}

/** Page title row (DESIGN.md): 20px title, one-line description, actions right, hairline below. */
export function PageHeader({
  title,
  description,
  actions,
  meta,
  divider = true,
  className,
}: PageHeaderProps) {
  return (
    <header
      className={cn(
        'flex flex-wrap items-start justify-between gap-4',
        divider && 'border-b pb-5',
        className,
      )}
    >
      <div className="min-w-0 space-y-1">
        <h1 className="text-xl font-semibold">{title}</h1>
        {description ? <p className="text-sm text-muted-foreground">{description}</p> : null}
        {meta ? (
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 pt-0.5 text-[13px] text-muted-foreground">
            {meta}
          </div>
        ) : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </header>
  )
}
