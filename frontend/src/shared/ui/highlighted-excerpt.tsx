import type { ChainLink } from '../types'

type Excerpt = NonNullable<ChainLink['excerpt']>

/** Evidence text with the matched span marked. Every part is rendered as text, never HTML
 * (scam messages can carry markup). */
export function HighlightedExcerpt({ excerpt }: { excerpt: Excerpt }) {
  const { text, highlight_start: start, highlight_end: end } = excerpt
  return (
    <p className="font-mono text-[13px] break-words whitespace-pre-line text-muted-foreground">
      {text.slice(0, start)}
      <mark className="rounded bg-primary/15 px-0.5 text-foreground">{text.slice(start, end)}</mark>
      {text.slice(end)}
    </p>
  )
}
