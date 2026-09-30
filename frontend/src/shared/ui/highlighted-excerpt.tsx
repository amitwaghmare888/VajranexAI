import { cn } from '@/shared/lib/utils'

/** Evidence text around a match; `text[highlight_start:highlight_end]` is the match. */
export interface Excerpt {
  text: string
  highlight_start: number
  highlight_end: number
}

/** Evidence text with the matched span marked. Every part is rendered as text, never HTML
 * (scam messages can carry markup). */
export function HighlightedExcerpt({
  excerpt,
  className,
}: {
  excerpt: Excerpt
  className?: string
}) {
  const { text, highlight_start: start, highlight_end: end } = excerpt
  return (
    <p
      className={cn(
        'font-mono text-[13px] break-words whitespace-pre-line text-muted-foreground',
        className,
      )}
    >
      {text.slice(0, start)}
      <mark className="rounded bg-primary/15 px-0.5 text-foreground">{text.slice(start, end)}</mark>
      {text.slice(end)}
    </p>
  )
}
