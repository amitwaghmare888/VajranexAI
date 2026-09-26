import type { ComponentProps } from 'react'

import { cn } from '@/shared/lib/utils'

interface MonoTextProps extends ComponentProps<'span'> {
  /** Clip long values (hashes, URLs) with an ellipsis; the full value stays in the tooltip. */
  truncate?: boolean
}

/**
 * Evidence text in JetBrains Mono with tabular figures: hashes, case IDs, phone numbers, URLs,
 * UPI IDs and confidence values. Always rendered as text, never as HTML.
 */
export function MonoText({
  truncate = false,
  className,
  title,
  children,
  ...props
}: MonoTextProps) {
  const fullText =
    typeof children === 'string' || typeof children === 'number' ? String(children) : undefined
  return (
    <span
      className={cn(
        'font-mono tabular-nums',
        truncate && 'inline-block max-w-full truncate align-bottom',
        className,
      )}
      title={title ?? (truncate ? fullText : undefined)}
      {...props}
    >
      {children}
    </span>
  )
}
